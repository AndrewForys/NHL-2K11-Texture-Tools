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
import shutil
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
    """Print the application's main menu and workflow options."""
    print(
        "===NHL 2K11 Texture Tool===\n"
        "By Andrew Forys (github.com/AndrewForys)\n"
        "-----------------------------\n"
        "1 - Extract and render textures\n"
        "2 - Repack textures into .iff files\n"
        "3 - Patch .iff files into 0A\n"
        "4 - Revert 0A to original state\n"
        "5 - Cleanup exported files\n"
        "q - Exit"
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


#region 1 - Extract and render textures
def csv_handling_menu():
    """Show CSV handling options and create the CSV file if necessary.
    
    Returns:
        str: User's choice for handling the CSV file: "", "n", or "s".
    """
    OUT_IFF.mkdir(exist_ok=True)
    csv_behavior = input(
        "textures.csv options:\n"
        "  Enter   - Append data to the existing CSV file (will create new file if it doesn't exist)\n"
        "  'n'     - Create a new CSV file (overwrite existing)\n"
        "  's'     - Skip CSV output; leave existing file unchanged\n"
        "Selection: "
    ).strip().lower()

    if os.path.exists(TEXTURES_CSV):
        if csv_behavior == "n":
            os.remove(TEXTURES_CSV)
        elif csv_behavior == "s":
            print("Skipping CSV output; existing textures.csv will remain unchanged.")

    if (not os.path.exists(TEXTURES_CSV)) and (csv_behavior != "s"):
        scripts.csv_utils.create_csv_file(TEXTURES_CSV, ["slot name", "png name"])

    return csv_behavior


def extract_iff(ads=None):
    """Use ``extract_entries.py`` to extract user-selected textures from 0A.

    Args:
        ads (list[str], optional): List of team abbreviations for rink board ads to extract. If ``None``, the user is prompted for input.
    
    Returns:
        float: Start time of the extraction process to be used with create_png_from_iff
        so that only newly extracted files are processed.
    """
    if ads is not None:
        names = [f"rink_{abbr}" for abbr in ads] if ads != ["all"] else ["rink_*"]
    else:
        names = input("Enter the names of the textures to extract (space-separated): ").split()

    start_time = time.time() - 2
    run_helper_script("scripts/extract_entries.py", CSV_PATH, ARCHIVE_0A, ARCHIVE_0B, OUT_IFF, *names)
    return start_time


def create_png_from_iff(extract_time, csv_behavior):
    """Use render_iff.py to convert newly extracted IFF files into PNG images.
    
    Args:
        extract_time (float): Start time of the extraction process (from extract_iff) to filter for newly extracted files.
        csv_behavior (str): User's choice for handling the CSV file: "", "n", or "s" (from csv_handling_menu).
    """
    new_files = sorted(f for f in OUT_IFF.glob("*.iff") if f.stat().st_mtime >= extract_time)

    errors = []
    for file in new_files:
        # Uniform IFFs use their built-in layout; other IFF types enable auto-detection.
        extra = [] if file.stem.startswith("uniform_") else ["--auto"]
        result = run_helper_script("scripts/render_iff.py", *extra, str(file), check=False, stderr=subprocess.DEVNULL, stdout=subprocess.PIPE)
        name = file.stem
        # The helper returns: file, texture count, then one PNG name per slot.
        fields = result.stdout.strip().split("\t")
        count = int(fields[1])
        if count == 0:
            errors.append(name)
            continue

        if csv_behavior != "s":
            png_names = [Path(p).name for p in fields[2:]]
            scripts.csv_utils.append_row_to_csv(TEXTURES_CSV, [name] + png_names)

    if errors:
        print("The following textures could not be rendered. Verify the names with the CSV file and try again")
        for name in errors:
            print(f" - {name}")

    if csv_behavior == "s":
        input("Done. Press Enter to return to the extract and render menu...")
    elif csv_behavior == "n":
        print(f"Done. {TEXTURES_CSV} created.")
        input("Press Enter to return to the extract and render menu...")
    else:
        print(f"Done. {TEXTURES_CSV} updated.")
        input("Press Enter to return to the extract and render menu...")


def render_ads(abbreviations):
    """Use ads.py to extract and render rink board ads."""
    run_helper_script("scripts/ads.py", "export", *abbreviations, check=False)


def extract_and_render_menu():
    """Show extraction and rendering options and call the appropriate helper script."""
    OUT_IFF.mkdir(exist_ok=True)
    while True:
        extract_choice = input(
            "Extraction and rendering options:\n"
            "1 - Jerseys, ice, and zamboni textures\n"
            "2 - Rink board ads\n"
            "q - Back to main menu\n"
            "Enter your choice: "
        )
        if extract_choice == "1":
            csv_behavior = csv_handling_menu()
            extract_time = extract_iff()
            create_png_from_iff(extract_time, csv_behavior)
        elif extract_choice == "2":
            abbreviations = input("Enter the team abbreviations to extract and render ads (space-separated, or 'all'): ").split()
            extract_iff(abbreviations)
            render_ads(abbreviations)
        elif extract_choice == "q":
            break
        else:
            print("Invalid choice.")
#endregion 1


#region 2 - Repack textures into IFF files
def repack_iff():
    """Rebuild IFF files using edited PNGs listed in ``textures.csv``."""
    IN_IFF.mkdir(exist_ok=True)

    # The first CSV row contains headers, so begin at the first data record.
    length = scripts.csv_utils.get_length_of_csv(TEXTURES_CSV)
    for record in range(1, length):
        filename_import = scripts.csv_utils.get_field(TEXTURES_CSV, record, 0)
        filename_export = scripts.csv_utils.get_field(TEXTURES_CSV, record, 0)
        slot_0 = scripts.csv_utils.get_field(TEXTURES_CSV, record, 1)

        # Some textures have only one slot, so this handles the IndexError that occurs when trying to access a non-existent second slot.
        try:
            slot_1 = scripts.csv_utils.get_field(TEXTURES_CSV, record, 2)
        except IndexError:
            slot_1 = None

        if not slot_1:
            repack_args = [os.path.join(OUT_IFF, filename_export + ".iff"), os.path.join(IN_IFF, filename_import + ".iff"), '0=' + os.path.join(IN, slot_0)]
        else:
            repack_args = [os.path.join(OUT_IFF, filename_export + ".iff"), os.path.join(IN_IFF, filename_import + ".iff"), '0=' + os.path.join(IN, slot_0), '1=' + os.path.join(IN, slot_1)]
        run_helper_script("scripts/tex_import.py", *repack_args, check=False)
    input("Done. Press Enter to return to the main menu...")

def repack_iff_menu():
    """Show repacking options and call the appropriate helper script."""
    while True:
        repack_choice = input(
            "Repacking options:\n"
            "1 - Jerseys, ice, and zamboni textures\n"
            "2 - Rink board ads\n"
            "q - Back to main menu\n"
            "Enter your choice: "
        )
        if repack_choice == "1":
            repack_iff()
        elif repack_choice == "2":
            run_helper_script("scripts/ads.py", "import", check=False)
        elif repack_choice == "q":
            break
        else:
            print("Invalid choice.")
#endregion 2


#region 3/4 - Patch IFF files into 0A / Revert 0A to original state
def run_repacking():
    """Dry-run and then patch rebuilt IFF files into ``0A``.

    The dry run verifies that all replacement files fit before the archive is
    modified.
    """

    # patch_entries.py expects alternating replacement-file and archive-entry-name arguments.
    patch_args = []
    for file in IN_IFF.glob("*.iff"):
        name = file.stem
        new_file = str(file.resolve())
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
#endregion 3/4


#region 5 - Cleanup exported files
def cleanup_counter_and_check(types):
    """Count matching exported files and ask the user to confirm deletion.

    Args:
        types (list[str]): File categories to inspect: ``png``, ``iff``, or ``csv``.

    Returns:
        bool: ``True`` if the user confirms deletion, ``False`` if they cancel or no files are found.
    """
    paths = {"png": OUT, "iff": OUT_IFF, "csv": TEXTURES_CSV, "dir": OUT}
    delete_list = []
    for file_type in types:
        path = paths[file_type]
        if file_type == "csv":
            if path.exists():
                delete_list.append("textures.csv")

        if file_type == "dir":
            dir_count = sum(1 for d in path.glob("*") if d.is_dir() and not d.name.startswith("iff_files"))
            if dir_count > 0:
                delete_list.append(f"{dir_count} ads folders")
            continue

        count = sum(1 for _ in path.glob(f"*.{file_type}"))
        if count > 0:
            delete_list.append(f"{count} {file_type} files")
    if not delete_list:
        print("No files found to delete.")
        return False

    # Require an explicit typed confirmation before deleting workspace data.
    print("The following will be deleted:")
    for item in delete_list:
        print(f" - {item}")
    confirmation = input("Type 'delete' to confirm: ").strip().lower()
    if confirmation == "delete":
        return True
    else:
        print("Deletion canceled.")
        return False


def cleanup_exported_images():
    """Delete every PNG file in the export directory."""
    for file in OUT.glob("*.png"):
        os.remove(file)
    return


def cleanup_exported_iff_files():
    """Delete every IFF file in ``export/iff_files``."""
    for file in OUT_IFF.glob("*.iff"):
        os.remove(file)
    return


def cleanup_textures_csv():
    """Delete ``export/textures.csv``.
    The conditional is included to avoid a FileNotFoundError during a delete all operation if the file doesn't exist.
    """
    if TEXTURES_CSV.exists():
        os.remove(TEXTURES_CSV)
    return


def cleanup_ads_folders():
    """Delete ads folders in the export directory. """
    for folder in OUT.glob("*"):
        if folder.is_dir() and not folder.name.startswith("iff_files"):
            shutil.rmtree(folder)
    return


def cleanup_menu():
    """Show cleanup choices and call functions to delete the selected exported data."""
    while True:
        cleanup_choice = input(
            "Export cleanup options:\n"
            "  '1' - Delete exported images\n"
            "  '2' - Delete exported .iff files\n"
            "  '3' - Delete textures.csv\n"
            "  '4' - Delete ads folders\n"
            "  '5' - Delete all exported data\n"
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
            # Delete ads folders
            confirm = cleanup_counter_and_check(["dir"])
            if confirm:
                cleanup_ads_folders()
                input("All ads folders have been deleted. Press Enter to return to the cleanup menu...")
            else:
                input("No ads folders were deleted. Press Enter to return to the cleanup menu...")
        elif cleanup_choice == "5":
            # Delete all exported data
            confirm = cleanup_counter_and_check(["png", "iff", "csv", "dir"])
            if confirm:
                cleanup_exported_images()
                cleanup_exported_iff_files()
                cleanup_textures_csv()
                cleanup_ads_folders()
                input("All exported data has been deleted. Press Enter to return to the cleanup menu...")
            else:
                input("No files were deleted. Press Enter to return to the cleanup menu...")
        elif cleanup_choice == "q":
            print("Nothing deleted. Returning to the main menu...")
            break
        else:
            print("Invalid choice; nothing deleted.")
#endregion 5


def main():
    """Create working directories and run the interactive menu loop."""
    # Helper scripts expect these directories to exist before a workflow starts.
    IN.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    while True:
        print_top_menu()
        choice = input("Enter your selection: ").strip()
        if choice == "1":
            extract_and_render_menu()
        elif choice == "2":
            repack_iff_menu()
        elif choice == "3":
            run_repacking()
        elif choice == "4":
            run_revert()
        elif choice == "5":
            cleanup_menu()
        elif choice == "q":
            print("Exiting the tool. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter the number corresponding one of the options above.")

if __name__ == "__main__":
    main()
