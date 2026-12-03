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


def main():
    """Main function for the NHL 2K11 Texture Tool."""
    # create the input, output, and working directories if it doesn't exist
    Path(IN).mkdir(exist_ok=True)
    Path(OUT).mkdir(exist_ok=True)
    Path(WORK).mkdir(exist_ok=True)

    while True:
        print_top_menu()
        choice = input("Enter your choice (1-3): ").strip()
        if choice == "1":
            # run_extraction_and_rendering()
            pass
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