"""All-in one wrapper for extracting and rendering jersey textures from NHL 2K11.

Author: Andrew Forys
github.com/AndrewForys
"""

import subprocess
import sys
import os
from pathlib import Path

CSV_PATH = "nhl2k11_table.csv"
ARCHIVE_0A = "0A"
ARCHIVE_0B = "-"
OUT = "export"

def run(*args, check=True):
    return subprocess.run([sys.executable, *args], check=check)


def main():
    os.makedirs(OUT, exist_ok=True)
    names = input("Enter the names of the jersey textures to extract (space-separated): ").split()
    names = [str(Path(name.strip().lower()).with_suffix(".iff")) for name in names]

    run("scripts/extract_entries.py", CSV_PATH, ARCHIVE_0A, ARCHIVE_0B, OUT, *names)
    for name in names:
        run("scripts/render_iff.py", f"{OUT}/{name}")

if __name__ == "__main__":
    main()