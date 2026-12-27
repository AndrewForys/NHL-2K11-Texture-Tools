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
        "2 - Repack textures into .iff files\n"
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


#region 1 - Extract ands render textures
def run_extraction_and_rendering():
    """Extract selected IFF entries, render them, and create a texture CSV.

    The workflow asks for texture names, extracts matching entries from ``0A``
    and ``0B``, renders every resulting IFF, and records successful PNG names
    in ``export/textures.csv``.
    """
    # setup working directories and CSV file
    OUT_IFF.mkdir(exist_ok=True) # create export/iff_files if it doesn't exist
    csv_behavior = input(
        "textures.csv options:\n"
        "  Enter   - Append data to the existing CSV file (will create new file if it doesn't exist)\n"
        "  'n'     - Create a new CSV file (overwrite existing)\n"
        "  's'     - Skip CSV output; leave existing file unchanged\n"
        "Selection: "
    ).strip().lower()

    if os.path.exists(TEXTURES_CSV): # check if textures.csv already exists
        if csv_behavior == "n":
            os.remove(TEXTURES_CSV)
        elif csv_behavior == "s":
            print("Skipping CSV output; existing textures.csv will remain unchanged.")
    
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
#endregion 1 - Extract and render textures


#region 2 - Repack textures into .iff files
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
#endregion 2 - Repack textures into .iff files


#region 3/4 - Patch .iff files into 0A; Revert 0A to original state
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
#endregion 3/4 - Patch .iff files into 0A; Revert 0A to original state


#region 5 - Cleanup exported files
def cleanup_counter_and_check(types):
    """Ask the user for confirmation to delete files at a path.

    Args:
        types (list of Path): List of extensions to check for files to delete.

    Returns:
        bool: True if the user confirms deletion, False if they cancel or no files are found.
    """
    paths = {"png": OUT, "iff": OUT_IFF, "csv": TEXTURES_CSV} # dictionary mapping file types to their respective paths
    delete_list = [] # create a list to hold the number and type of files that will be deleted
    for file_type in types:
        path = paths[file_type]
        if file_type == "csv": # only one CSV file is expected, so check if it exists and add it to the delete list if it does
            if path.exists():
                delete_list.append("textures.csv")
        count = sum(1 for _ in path.glob(f"*.{file_type}")) # get the count of files of the specified type in the path
        if count > 0:
            delete_list.append(f"{count} {file_type} files")
    if not delete_list: # if no files were found to delete, inform the user and return False
        print("No files found to delete.")
        return False

    # Ask the user for confirmation to delete the files
    print("The following will be deleted:")
    for item in delete_list:
        print(f" - {item}")
    confirmation = input("Type 'delete' to confirm: ").strip().lower()
    if confirmation == "delete": # if the user confirms deletion, return True
        return True
    else: # if the user cancels deletion, inform them and return False
        print("Deletion canceled.")
        return False


def cleanup_exported_images():
    """Delete all exported PNG images in the export directory."""
    for file in OUT.glob("*.png"):
        os.remove(file)
    return


def cleanup_exported_iff_files():
    """Delete all exported .iff files in the export/iff_files directory."""
    for file in OUT_IFF.glob("*.iff"):
        os.remove(file)
    return


def cleanup_textures_csv():
    """Delete the textures.csv file in the export directory."""
    if TEXTURES_CSV.exists():
        os.remove(TEXTURES_CSV)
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
            confirm = cleanup_counter_and_check(["png"])
            if confirm:
                cleanup_exported_images()
                input("All exported images have been deleted. Press Enter to return to the cleanup menu...")
            else:
                input("No images were deleted. Press Enter to return to the cleanup menu...")
        elif cleanup_choice == "2":
            # Delete exported .iff files
            confirm = cleanup_counter_and_check(["iff"])
            if confirm:
                cleanup_exported_iff_files()
                input("All exported .iff files have been deleted. Press Enter to return to the cleanup menu...")
            else:
                input("No .iff files were deleted. Press Enter to return to the cleanup menu...")
        elif cleanup_choice == "3":
            # Delete textures.csv
            confirm = cleanup_counter_and_check(["csv"])
            if confirm:
                cleanup_textures_csv()
                input("textures.csv has been deleted. Press Enter to return to the cleanup menu...")
            else:
                input("textures.csv not deleted. Press Enter to return to the cleanup menu...")
        elif cleanup_choice == "4":
            # Delete all exported data
            confirm = cleanup_counter_and_check(["png", "iff", "csv"])
            if confirm:
                cleanup_exported_images()
                cleanup_exported_iff_files()
                cleanup_textures_csv()
                input("All exported data has been deleted. Press Enter to return to the cleanup menu...")
            else:
                input("No files were deleted. Press Enter to return to the cleanup menu...")
        elif cleanup_choice == "q":
            print("Nothing deleted. Returning to the main menu...")
            break
        else:
            print("Invalid choice; nothing deleted.")
#endregion 5 - Cleanup exported files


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
