"""A true all-in-one tool for extracting, rendering, and repacking
jerseys from NHL 2K11 for the Wii.

Author: Andrew Forys
github.com/AndrewForys
"""

import os
import sys
import subprocess
from pathlib import Path
import scripts.csv_utils

CSV_PATH = "nhl2k11_table.csv"
ARCHIVE_0A = "0A"
ARCHIVE_0B = "-"
IN = "import"
OUT = "export"
WORK = "export/iff_files"


def print_top_menu():
    """Prints the top menu for the NHL 2K11 Texture Tool."""
    print("===NHL 2K11 Texture Tool===")
    print("By Andrew Forys (github.com/AndrewForys)")
    print("-----------------------------")
    print("1 - Extract and render jersey textures")
    print("2 - Repack jersey textures into .iff files")
    print("3 - Exit")


def run_helper_script(*args, check=True, stderr=None):
    """Runs a helper script using the current Python interpreter."""
    return subprocess.run([sys.executable, *args], check=check, stderr=stderr)


def run_extraction_and_rendering():
    names = input("Enter the names of the jersey textures to extract (space-separated): ").split()
    names = [str(Path(name.strip().lower()).with_suffix(".iff")) for name in names]
    Path(WORK).mkdir(exist_ok=True)

    run_helper_script("scripts/extract_entries.py", CSV_PATH, ARCHIVE_0A, ARCHIVE_0B, WORK, *names)
    errors = []
    for name in names:
        try:
            run_helper_script("scripts/render_iff.py", f"{WORK}/{name}", stderr=subprocess.DEVNULL)
        except (subprocess.CalledProcessError):
            print(f"ERROR: failed to render {name}")
            errors.append(name)

    if errors:
        print("The following textures could not be rendered. Verify the names with the CSV file and try again")
        for name in errors:
            print(f" - {name}")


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
            # run_repacking()
            pass
        elif choice == "3":
            print("Exiting the tool. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter a number between 1 and 3.")

if __name__ == "__main__":
    main()