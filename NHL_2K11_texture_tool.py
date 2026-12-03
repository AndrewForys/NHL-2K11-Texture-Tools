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


def print_top_menu():
    """Prints the top menu for the NHL 2K11 Texture Tool."""
    print("===NHL 2K11 Texture Tool===")
    print("By Andrew Forys (github.com/AndrewForys)")
    print("-----------------------------")
    print("1 - Extract and render jersey textures")
    print("2 - Repack jersey textures into .iff files")
    print("3 - Exit")


def main():
    """Main function for the NHL 2K11 Texture Tool."""
    while True:
        print_top_menu()
        choice = input("Enter your choice (1-3): ").strip()
        if choice == "1":
            run_extraction_and_rendering()
        elif choice == "2":
            run_repacking()
        elif choice == "3":
            print("Exiting the tool. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter a number between 1 and 3.")

if __name__ == "__main__":
    main()