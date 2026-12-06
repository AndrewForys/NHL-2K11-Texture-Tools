"""A true all-in-one tool for extracting, rendering, and repacking
jerseys from NHL 2K11 for the Wii.

Author: Andrew Forys
github.com/AndrewForys
"""

import glob
import os
import sys
import subprocess
from pathlib import Path
from turtle import undo
import scripts.csv_utils

CSV_PATH = "nhl2k11_table.csv"
ARCHIVE_0A = "0A"
ARCHIVE_0B = "-"
IN = "import"
OUT = "export"
IN_IFF = "import/iff_files"
OUT_IFF = "export/iff_files"


def print_top_menu():
    """Prints the top menu for the NHL 2K11 Texture Tool."""
    print("===NHL 2K11 Texture Tool===")
    print("By Andrew Forys (github.com/AndrewForys)")
    print("-----------------------------")
    print("1 - Extract and render jersey textures")
    print("2 - Repack jersey textures into .iff files and patch game archives")
    print("3 - Revert 0A to original state")
    print("4 - Exit")


def run_helper_script(*args, check=True, stderr=None):
    """Runs a helper script using the current Python interpreter."""
    return subprocess.run([sys.executable, *args], check=check, stderr=stderr)

def tex_import_csv_mod(record):
    """Modifies a CSV record so that it can be used as command-line arguments for the tex_import.py script.
    
    ORIG.iff NEW.iff 0=image.png [1=image.png]
    
    Args:
        record (list): A list of strings representing a CSV record; passed by tex_import.py.
    """
    record[0] = f"{OUT_IFF}/{record[0]}.iff {IN_IFF}/{record[0]}.iff"
    for i in range(1, len(record)):
        record[i] = f"{i - 1}={IN}/{record[i]}"
    return record


def run_extraction_and_rendering():
    """Runs the extraction and rendering process for jersey textures. Creates a CSV file with the extracted texture information."""
    names = input("Enter the names of the jersey textures to extract (space-separated): ").split()
    names = [str(Path(name.strip().lower()).with_suffix('')) for name in names]
    Path(OUT_IFF).mkdir(exist_ok=True)
    os.remove(f"{OUT}/textures.csv") if os.path.exists(f"{OUT}/textures.csv") else None
    scripts.csv_utils.create_csv_file(f"{OUT}/textures.csv", ["slot name", "png name"])

    run_helper_script("scripts/extract_entries.py", CSV_PATH, ARCHIVE_0A, ARCHIVE_0B, OUT_IFF, *names)
    errors = []
    for name in names:
        try:
            run_helper_script("scripts/render_iff.py", f"{OUT_IFF}/{Path(name).with_suffix(".iff")}", stderr=subprocess.DEVNULL)

            # update the CSV
            pngs = sorted(glob.glob(os.path.join(OUT, name + "_tex*.png")))
            csv_fields = [name]
            for n in range(len(pngs)):
                csv_fields.append(f"{name}_tex{n}.png")
            scripts.csv_utils.append_row_to_csv(f"{OUT}/textures.csv", csv_fields)       
        except (subprocess.CalledProcessError):
            print(f"ERROR: failed to render {name}")
            errors.append(name)

    if errors:
        print("The following textures could not be rendered. Verify the names with the CSV file and try again")
        for name in errors:
            print(f" - {name}")

    input(f"Done. {OUT}/textures.csv created. \
          \nMove it out of {OUT}/ or rename it, otherwise it will be overwritten on next run. \
          \nPress Enter to return to the main menu...")


def run_repacking():
    """Runs the repacking process for jersey textures."""
    Path(IN_IFF).mkdir(exist_ok=True)
        
    # tex_import
    length = scripts.csv_utils.get_length_of_csv(f"{OUT}/textures.csv")

    for record in range(1, length):    # Skip the header row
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
        # print(f"Running tex_import.py with the following arguments: {repack_args}") # debugging line
        run_helper_script("scripts/tex_import.py", *repack_args, check=False)

    # patch_entries
    # create a list of arguments for patch_entries.py
    patch_args = []
    for record in range(1, length):   # Skip the header row
        name = scripts.csv_utils.get_field(f"{OUT}/textures.csv", record, 0)    # get the name of the texture from the CSV
        new_file = os.path.join(IN_IFF, name + ".iff")    # use that name to create the path to the new .iff file
        patch_args += [new_file, name]    # add the new .iff file and the name of the texture to the list of arguments for patch_entries.py
        
    # print("Running patch_entries.py with the following arguments:") # debugging lines
    # for arg in patch_args:
    #     print(f"  {arg}")
    dry_result = run_helper_script("scripts/patch_entries.py", CSV_PATH, ARCHIVE_0A, "copy", *patch_args, "--dry", check=True)   # dry run to ensure files fit in the archive
    if dry_result.returncode == 0:
        run_helper_script("scripts/patch_entries.py", CSV_PATH, ARCHIVE_0A, "copy", *patch_args, check=True)   # run patch_entries.py without the --dry flag to actually patch the game archives
        print("Done. All files have been repacked and patched into 0A.")
        input("Press Enter to return to the main menu...")
    else:
        print("ERROR: One or more files do not fit in the archive. Please check the output above for details.")
        input("Press Enter to return to the main menu...")


def run_revert():
    """Reverts the 0A archive to its original state using the undo functionality of patch_entries.py and deletes the contents of the patch_undo directory."""
    if not os.path.exists("patch_undo/manifest.json"):    # check if the manifest.json file exists in the patch_undo directory before attempting to revert 0A
        print("There are no patches to revert. (patch_undo/manifest.json does not exist.)")
    else:
        result = run_helper_script("scripts/patch_entries.py", CSV_PATH, ARCHIVE_0A, 'undo', check=True)

        if result.returncode == 0:
            for f in os.listdir("patch_undo"): os.remove(os.path.join("patch_undo", f))    # delete all files in the patch_undo directory
            print("Done. 0A has been reverted to its original state.")
        else:
            print("ERROR: Failed to revert 0A to its original state.")
    input("Press Enter to return to the main menu...")

def main():
    """Main function for the NHL 2K11 Texture Tool."""
    # create the import and export directories if it doesn't exist
    Path(IN).mkdir(exist_ok=True)
    Path(OUT).mkdir(exist_ok=True)

    while True:
        print_top_menu()
        choice = input("Enter your choice (1-3): ").strip()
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
