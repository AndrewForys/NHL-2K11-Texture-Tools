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

CSV_PATH = Path("nhl2k11_table.csv")
ARCHIVE_0A = Path("0A")
ARCHIVE_0B = "-"
IN = Path("import")
OUT = Path("export")
IN_IFF = Path("import/iff_files")
OUT_IFF = Path("export/iff_files")
TEXTURES_CSV = Path("export/textures.csv")


def print_top_menu():
    """Print the main menu and available workflow options."""
    print(
        "===NHL 2K11 Texture Tool===\n"
        "By Andrew Forys (github.com/AndrewForys)\n"
        "-----------------------------\n"
        "1 - Extract and render textures\n"
        "2 - Repack jersey textures into .iff files\n"
        "3 - Patch .iff files into 0A\n"
        "4 - Revert 0A to original state\n"
        "5 - Cleanup exported files\n"
        "6 - Exit"
    )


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
    OUT_IFF.mkdir(exist_ok=True) # create export/iff_files if it doesn't exist
    if os.path.exists(TEXTURES_CSV): # check if textures.csv already exists and ask the user if they want to keep it
        csv_behavior = input(
            "textures.csv options:\n"
            "  Enter   - Append data to the existing CSV file\n"
            "  'n'     - Create a new CSV file (overwrite existing)\n"
            "  's'     - Skip CSV output; leave existing file unchanged\n"
            "Selection: "
        ).strip().lower()

        if csv_behavior == "n":
            os.remove(TEXTURES_CSV)
    
    if not os.path.exists(TEXTURES_CSV):
        scripts.csv_utils.create_csv_file(TEXTURES_CSV, ["slot name", "png name"])

    # Ask for archive entry names rather than requiring the user to find IFF paths.
    names = input("Enter the names of the textures to extract (space-separated): ").split()

    start = time.time() - 2    # timing so that only newly created IFFs are processed, not old ones from previous runs; 2 seconds is a buffer to account for any clock drift or delays in file creation

    run_helper_script("scripts/extract_entries.py", CSV_PATH, ARCHIVE_0A, ARCHIVE_0B, OUT_IFF, *names)  # call the helper script to extract IFFs from 0A into export/iff_files
    new_files = sorted(f for f in OUT_IFF.glob("*.iff") if f.stat().st_mtime >= start)    # timing filter to only include newly created IFFs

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
        if csv_behavior != "s":  # If the user chose to skip CSV output, don't write to the CSV file.
            png_names = [Path(p).name for p in fields[2:]]
            scripts.csv_utils.append_row_to_csv(TEXTURES_CSV, [name] + png_names)

    if errors:
        print("The following textures could not be rendered. Verify the names with the CSV file and try again")
        for name in errors:
            print(f" - {name}")

    print(f"Done. {TEXTURES_CSV} created.")
    input("Press Enter to return to the main menu...")


def rebuild_iff():
    IN_IFF.mkdir(exist_ok=True) # create import/iff_files if it doesn't exist

    # The first CSV row contains headers, so begin at the first data record.
    length = scripts.csv_utils.get_length_of_csv(TEXTURES_CSV)
    for record in range(1, length):
        filename_import = scripts.csv_utils.get_field(TEXTURES_CSV, record, 0)
        filename_export = scripts.csv_utils.get_field(TEXTURES_CSV, record, 0)
        slot_0 = scripts.csv_utils.get_field(TEXTURES_CSV, record, 1)
        try:    # Some textures have only one slot, so this handles the IndexError that occurs when trying to access a non-existent second slot.
            slot_1 = scripts.csv_utils.get_field(TEXTURES_CSV, record, 2)
        except IndexError:
            slot_1 = None

        if not slot_1:
            repack_args = [os.path.join(OUT_IFF, filename_export + ".iff"), os.path.join(IN_IFF, filename_import + ".iff"), '0=' + os.path.join(IN, slot_0)]
        else:
            repack_args = [os.path.join(OUT_IFF, filename_export + ".iff"), os.path.join(IN_IFF, filename_import + ".iff"), '0=' + os.path.join(IN, slot_0), '1=' + os.path.join(IN, slot_1)]
        run_helper_script("scripts/tex_import.py", *repack_args, check=False)
    input("Done. Press Enter to return to the main menu...")

def run_repacking():
    """Patch IFF files into the extracted ``0A`` archive.

    A dry-run patch verifies archive space before the real patch is applied.
    """

    # Build alternating pairs of replacement IFF paths and destination entry names from files in import/iff_files. The helper script expects this format.
    patch_args = []
    for file in IN_IFF.glob("*.iff"):
        name = file.stem
        new_file = str(file.resolve())  # Use absolute path to avoid issues with relative paths in subprocesses.
        patch_args += [new_file, name]

    # Validate sizes before copying replacements into the archive.
    dry_result = run_helper_script("scripts/patch_entries.py", os.path.basename(CSV_PATH), os.path.basename(ARCHIVE_0A), "copy", *patch_args, "--dry", check=False)
    if dry_result.returncode == 0:
        run_helper_script("scripts/patch_entries.py", os.path.basename(CSV_PATH), os.path.basename(ARCHIVE_0A), "copy", *patch_args, check=True)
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


def cleanup_exported_images():
    """Delete all exported PNG images in the export directory."""
    file_count = sum(1 for _ in OUT.glob("*.png")) # get the count of exported PNG images in the export directory
    if file_count == 0:
        input("No exported PNG images found. Press Enter to return to the cleanup menu...")
        return
    
    confirmation = input(f"This will delete {file_count} exported PNG images. Type 'delete' to confirm: ").strip().lower()
    if confirmation == "delete":
        for file in OUT.glob("*.png"):
            os.remove(file)
        input("All exported images have been deleted. Press Enter to return to the cleanup menu...")
        return
    else:
        input("Nothing deleted. Press Enter to return to the cleanup menu...")
        return

def cleanup_menu():
    """Allow the user to choose which files to delete selected files from the export directory."""
    while True:
        cleanup_choice = input(
            "Export cleanup options:\n"
            "  '1' - Delete exported images\n"
            "  '2' - Delete exported .iff files\n"
            "  '3' - Delete textures.csv\n"
            "  '4' - Delete all exported data\n"
            "  'q' - Return without deleting\n"
            "Selection: "
        ).strip().lower()

        if cleanup_choice == "1":
            # Delete exported images
            cleanup_exported_images()
        elif cleanup_choice == "2":
            # Delete extracted .iff files
            pass
        elif cleanup_choice == "3":
            # Delete textures.csv
            pass
        elif cleanup_choice == "4":
            # Delete all exported data
            pass
        elif cleanup_choice == "q":
            print("Nothing deleted. Returning to the main menu...")
            break
        else:
            print("Invalid choice; nothing deleted.")



def main():
    """Create working directories and run the interactive menu loop."""
    # Helper scripts expect these directories to exist before a workflow starts.
    IN.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    while True:
        print_top_menu()
        choice = input("Enter your selection: ").strip()
        if choice == "1":
            run_extraction_and_rendering()
        elif choice == "2":
            rebuild_iff()
        elif choice == "3":
            run_repacking()
        elif choice == "4":
            run_revert()
        elif choice == "5":
            cleanup_menu()
        elif choice == "6":
            print("Exiting the tool. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter the number corresponding one of the options above.")

if __name__ == "__main__":
    main()
