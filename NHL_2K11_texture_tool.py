"""Command-line interface for extracting, rendering, and repacking
jersey textures from NHL 2K11 for the Wii.

The menu delegates texture work to helper scripts in ``scripts/`` and uses
``export/`` and ``import/`` for files produced or consumed by those scripts.

Author: Andrew Forys
github.com/AndrewForys
"""

import os
import sys
import subprocess
import time
from pathlib import Path
import scripts.csv_utils

CSV_PATH = "nhl2k11_table.csv"
ARCHIVE_0A = "0A"
ARCHIVE_0B = "-"
IN = "import"
OUT = "export"
IN_IFF = "import/iff_files"
OUT_IFF = "export/iff_files"
TEXTURE_CSV = "export/textures.csv"


def print_top_menu():
    """Print the main menu and available workflow options."""
    print("===NHL 2K11 Texture Tool===")
    print("By Andrew Forys (github.com/AndrewForys)")
    print("-----------------------------")
    print("1 - Extract and render textures")
    print("2 - Repack jersey textures into .iff files and patch game archives")
    print("3 - Revert 0A to original state")
    print("4 - Exit")


def run_helper_script(*args, check=True, stderr=None, stdout=None):
    """Run a helper script with the current Python interpreter.

    Args:
        *args: Script path and command-line arguments passed to Python.
        check (bool, optional): Raise ``CalledProcessError`` for non-zero exit
            codes. Defaults to ``True``.
        stderr: Optional value for the child process's standard error stream.
        stdout: Optional value for the child process's standard output stream.

    Returns:
        subprocess.CompletedProcess: The completed helper process.
    """
    return subprocess.run([sys.executable, *args], check=check, stderr=stderr, stdout=stdout, text=True)


def run_extraction_and_rendering():
    """Extract selected IFF entries, render them, and create a texture CSV.

    The workflow asks for texture names, extracts matching entries from ``0A``
    and ``0B``, renders every resulting IFF, and records successful PNG names
    in ``export/textures.csv``.
    """
    # setup working directories and CSV file
    Path(OUT_IFF).mkdir(exist_ok=True) # create export/iff_files if it doesn't exist
    if os.path.exists(f"{OUT}/textures.csv"): # check if textures.csv already exists and ask the user if they want to keep it
        keep = input("Keep current textures.csv? y/n: ").strip().lower()
        if keep == "n":
            os.remove(f"{OUT}/textures.csv")
    
    if not os.path.exists(f"{OUT}/textures.csv"):
        scripts.csv_utils.create_csv_file(f"{OUT}/textures.csv", ["slot name", "png name"])

    # Ask for archive entry names rather than requiring the user to find IFF paths.
    names = input("Enter the names of the textures to extract (space-separated): ").split()

    start = time.time() - 2    # timing so that only newly created IFFs are processed, not old ones from previous runs; 2 seconds is a buffer to account for any clock drift or delays in file creation

    run_helper_script("scripts/extract_entries.py", CSV_PATH, ARCHIVE_0A, ARCHIVE_0B, OUT_IFF, *names)  # call the helper script to extract IFFs from 0A into export/iff_files
    new_files = sorted(f for f in Path(OUT_IFF).glob("*.iff") if f.stat().st_mtime >= start)    # timing filter to only include newly created IFFs

    errors = []
    for file in new_files:  # only newly created IFFs are processed, not old ones from previous runs
        extra = [] if file.stem.startswith("uniform_") else ["--auto"]
        result = run_helper_script("scripts/render_iff.py", *extra, str(file), check=False, stderr=subprocess.DEVNULL, stdout=subprocess.PIPE)
        name = file.stem
        # The helper returns: file, texture count, then one PNG name per slot.
        fields = result.stdout.strip().split("\t")
        count = int(fields[1])
        if count == 0:
            errors.append(name)
            continue

        png_names = [Path(p).name for p in fields[2:]]
        scripts.csv_utils.append_row_to_csv(f"{OUT}/textures.csv", [name] + png_names)

    if errors:
        print("The following textures could not be rendered. Verify the names with the CSV file and try again")
        for name in errors:
            print(f" - {name}")

    print(f"Done. {OUT}/textures.csv created.")
    input("Press Enter to return to the main menu...")


def run_repacking():
    """Rebuild edited IFFs and patch them into the extracted ``0A`` archive.

    Rows in ``export/textures.csv`` identify PNG files in ``import/`` and IFF
    archive slots to replace. A dry-run patch verifies archive space before
    the real patch is applied.
    """
    Path(IN_IFF).mkdir(exist_ok=True)

    # The first CSV row contains headers, so begin at the first data record.
    length = scripts.csv_utils.get_length_of_csv(f"{OUT}/textures.csv")
    for record in range(1, length):
        filename_import = scripts.csv_utils.get_field(f"{OUT}/textures.csv", record, 0)
        filename_export = scripts.csv_utils.get_field(f"{OUT}/textures.csv", record, 0)
        slot_0 = scripts.csv_utils.get_field(f"{OUT}/textures.csv", record, 1)
        try:
            slot_1 = scripts.csv_utils.get_field(f"{OUT}/textures.csv", record, 2)
        except IndexError:
            slot_1 = None

        if not slot_1:
            repack_args = [os.path.join(OUT_IFF, filename_export + ".iff"), os.path.join(IN_IFF, filename_import + ".iff"), '0=' + os.path.join(IN, slot_0)]
        else:
            repack_args = [os.path.join(OUT_IFF, filename_export + ".iff"), os.path.join(IN_IFF, filename_import + ".iff"), '0=' + os.path.join(IN, slot_0), '1=' + os.path.join(IN, slot_1)]
        run_helper_script("scripts/tex_import.py", *repack_args, check=False)

    # Build alternating pairs of replacement IFF paths and destination entry names from the first column of the CSV.
    patch_args = []
    for record in range(1, length):
        name = scripts.csv_utils.get_field(f"{OUT}/textures.csv", record, 0)
        new_file = os.path.join(IN_IFF, name + ".iff")
        patch_args += [new_file, name]

    # Validate sizes before copying replacements into the archive.
    dry_result = run_helper_script("scripts/patch_entries.py", CSV_PATH, ARCHIVE_0A, "copy", *patch_args, "--dry", check=True)
    if dry_result.returncode == 0:
        run_helper_script("scripts/patch_entries.py", CSV_PATH, ARCHIVE_0A, "copy", *patch_args, check=True)
        print("Done. All files have been repacked and patched into 0A.")
        input("Press Enter to return to the main menu...")
    else:
        print("ERROR: One or more files do not fit in the archive. Please check the output above for details.")
        input("Press Enter to return to the main menu...")


def run_revert():
    """Undo patches to ``0A`` and clear the patch undo directory.

    The patch manifest marks whether a previous patch operation can be
    reverted. Without it, no archive changes are attempted.
    """
    if not os.path.exists("patch_undo/manifest.json"):
        print("There are no patches to revert. (patch_undo/manifest.json does not exist.)")
    else:
        result = run_helper_script("scripts/patch_entries.py", CSV_PATH, ARCHIVE_0A, 'undo', check=True)

        if result.returncode == 0:
            # Remove undo artifacts after patch_entries confirms that 0A is restored.
            for f in os.listdir("patch_undo"):
                os.remove(os.path.join("patch_undo", f))
            print("Done. 0A has been reverted to its original state.")
        else:
            print("ERROR: Failed to revert 0A to its original state.")
    input("Press Enter to return to the main menu...")


def main():
    """Create working directories and run the interactive menu loop."""
    # Helper scripts expect these directories to exist before a workflow starts.
    Path(IN).mkdir(exist_ok=True)
    Path(OUT).mkdir(exist_ok=True)

    while True:
        print_top_menu()
        choice = input("Enter your choice (1-4): ").strip()
        if choice == "1":
            run_extraction_and_rendering()
        elif choice == "2":
            run_repacking()
        elif choice == "3":
            run_revert()
        elif choice == "4":
            print("Exiting the tool. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter the number corresponding one of the options above.")

if __name__ == "__main__":
    main()
