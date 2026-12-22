# NHL 2K11 (Wii) Jersey Tools

Command-line tools for extracting, viewing and replacing the jersey textures (and some in-game text) in the Wii
version of **NHL 2K11**, plus the file-format notes they are built on.

> **You need your own copy of the game.** This project contains no game data. It does not include any part of the
> disc, and it does not help you obtain one. Make the disc image from a copy you legally own.
> This is an unofficial fan project and is not affiliated with or endorsed by 2K, Visual Concepts or the NHL.
> Please don't share modified discs or extracted game files.

## AI Use Notice
These tools were developed with Anthropic Claude. Claude analyzed the file formats from data I extracted from my own copy of the game, 
wrote much of the underlying code, and drafted this documentation. I directed the project, supplied the game files and Dolphin memory dumps, ran every script, tested results in Dolphin, and wrote the primary wrapper function `NHL_2K11_texture_tool.py`.

Modules primarily written by me contain attribution in their top docstring.

## What you need

- Python 3.10 or newer, with `pip install numpy`.
- An extracted copy of the disc's `DATA/files/0A` (extracted with Dolphin or Wiimm's ISO Tools).
- [Wiimm's ISO Tools](https://wit.wiimm.de/wit) to extract and repack Wii disc images.
- [Dolphin](https://dolphin-emu.org/) to test changes and extract disc images.

`0A` must be exactly 2,146,435,072 bytes. The patcher refuses anything else.

| File | Description |
|------|-------------|
| `NHL_2K11_texture_tool.py` | All-in-one tool for extracting, rendering, and repacking textures. |
| `nhl2k11_table.csv` | Table of all 2,488 archive entries: CRC32 hash, offset, size, and the file name where known (1,781 names recovered). |
| `jersey_map.csv` | Reference list of every team's jersey files |
| **`scripts/`** | *Helper scripts. All files below live in this folder.* |
| &nbsp;&nbsp;&nbsp;↳ `cmpr.py` | GX CMPR (DXT1-style) texture decoder and encoder. Library only. |
| &nbsp;&nbsp;&nbsp;↳ `extract_entries.py` | Copies entries out of `0A`/`0B` into separate files. |
| &nbsp;&nbsp;&nbsp;↳ `iff2k.py` | Core library and tool: reads, decompresses and rebuilds `.iff` files. |
| &nbsp;&nbsp;&nbsp;↳ `render_iff.py` | Renders the textures in an `.iff` to PNG. |
| &nbsp;&nbsp;&nbsp;↳ `tex_import.py` | Builds a new `.iff` from edited PNGs. |
| &nbsp;&nbsp;&nbsp;↳ `patch_entries.py` | Writes new files into the slots in `0A`, with undo. |
| &nbsp;&nbsp;&nbsp;↳ `edit_strings.py` | Renames text inside an `.iff` (same length or shorter). |
| &nbsp;&nbsp;&nbsp;↳ `scan_iff.py` | Searches inside the decompressed contents of every `.iff`. |
| &nbsp;&nbsp;&nbsp;↳ `csv_utils.py` | A set of utility functions for working with CSV files. |

## Before you start

Folder layout. The tool uses relative paths, so keep everything in one folder and run it from there:
```
NHL-2K11-Texture-Tools/
├── NHL_2K11_texture_tool.py
├── nhl2k11_table.csv
├── jersey_map.csv
├── 0A                  (your extracted copy of DATA/files/0A)
├── export/             (created on run)
├── import/             (created on run)
└── scripts/            (all helper scripts)
```

Back up 0A. Option 2 modifies 0A in place. Keep a separate copy of the original before you start.

Keep this tool's folder separate from Dolphin's extracted game directory, so export/, import/ and patch_undo/ don't end up inside the game files.

## Quick start: How to use `NHL_2K11_texture_tool.py`

**`1 - Extract and render jersey textures`**
Enter the names of the textures (found in `nhl2k11_table.csv` or `jersey_map.csv`) you want to extract.
```
Enter the names of the jersey textures to extract (space-separated): uniform_buf_home uniform_base_buf_home uniform_frontend_buf_home
```
This will create the .iff files in `export/iff_files/` as well as .png images and `textures.csv` in `export/`.
___

**`2 - Repack jersey textures into .iff files`**
Rebuilds the .iff files from your edited PNGs for every row in `textures.csv`.

Before choosing this option:
1. Put your edited PNGs in `import/`. They can have any file names, but each image must be 1024x1024 with the elements in the same positions as the original.
2. Open `export/textures.csv` and replace the PNG names in the **second (and third) columns** with your files' names. The second column is texture 0 (the atlas, or the base layout for base files) and the third is texture 1 (the green element map, left empty for base files). The first column, the texture name, tells the tool which .iff to rebuild and which slot in `0A` to replace, so don't change it.
3. Delete the rows of any textures you aren't replacing.

This command will build .iff files even if they won't fit back into the game. The output will tell you the size difference between the original and new file; **it must be negative to patch into `0A`**.

**`3 - Patch .iff files into 0A`**
Patches the .iff files in `export/iff_files` into `0A`

1. Runs a dry run to check that every new file fits its slot in `0A`. If any file fails, **nothing is patched**.
2. Writes the new files into `0A`. The original bytes are saved in `patch_undo/`.

The dry run will fail on the first .iff file that does not fit.
You can repack and patch several times in a row. Each slot's original bytes are saved the first time it's patched, so option 3 always returns to the stock files.

**`4 - Revert 0A to original state`**
Restores every slot patched by option 2 to its original bytes and size, then removes `patch_undo/`. This returns `0A` to stock, however many times you patched. It can't undo just the latest patch.

If there's nothing to revert, the tool tells you and does nothing.
___

**`5 - Exit`**
Closes the tool. Nothing is changed.
___

## What the three files are

Each jersey kind of each team is three files:

| File name | Contents | Used for |
|---|---|---|
| `uniform_<team>_<kind>.iff` | Texture 0: colored **element atlas** (logos, numbers, letters, patches). Texture 1: the same layout as a solid-green **element map**. A 131,072-byte extra block (not decoded) follows. | In game |
| `uniform_base_<team>_<kind>.iff` | One texture: the **sweater layout** (body, sleeves, stripes) in the jersey's colors. | In game and team select screen |
| `uniform_frontend_<team>_<kind>.iff` | The same two textures as the main file. | Team select screen |

Kinds include `home`, `away`, `alt`, `mii`, retro sets such as `cl93_home` / `cl93_away`, Winter Classic sets such as
`wc08_alt`, and `crt_*` files. The `crt_*` files are recolorable **Create-a-Team templates** (red/green/blue zone
masks tinted at run time), not real team jerseys. `jersey_map.csv` lists every team and kind with its hashes and sizes.

## Script reference (for use with individual helper scripts)

### extract_entries.py
```
python extract_entries.py CSV 0A 0B OUTDIR NAME [NAME ...]
```
- `CSV`: `nhl2k11_table.csv`.
- `0A`: path to the extracted `0A`.
- `0B`: path to `0B`, or `-` if you don't have it.
- `OUTDIR`: output folder (created if missing; `.` for the current one).
- `NAME`: an entry name from the CSV (the `.iff` ending is optional) or an 8-digit CRC. Several allowed.

Prints `NAME: not in table` for names it can't find. That usually means an outdated CSV.

### render_iff.py
```
python render_iff.py FILE.iff [FILE2.iff ...]
```
Writes `FILE_tex0.png` (and `_tex1.png` if there is a second texture) next to each input. Takes `.iff` file
paths, not entry names. It assumes CMPR textures and guesses the size from the section length, so non-jersey files may
render as noise or print "too small to render". Decoding is done in pure Python and takes a few seconds per texture.

### tex_import.py
```
python tex_import.py ORIG.iff NEW.iff N=image.png [N=image.png]
python tex_import.py ORIG.iff --list
```
- `ORIG.iff`: the original extracted file.
- `NEW.iff`: the file to write.
- `N=image.png`: texture number `N` (`0` or `1`, matching the `_texN` names) and its replacement. Must be 1024x1024.
- `--list`: prints the texture layout and writes nothing.

Mip levels are regenerated from your image. Sections you didn't change (such as the display list) are copied from the
original byte for byte. Typical run time is a few seconds for a base file and about 15 seconds for a main file.
Texture layouts: the base file has one 1024x1024 texture with 11 mip levels; main and frontend have two 1024x1024
textures with 6 mip levels each. Other layouts are refused.

### patch_entries.py
```
python patch_entries.py CSV 0A copy SRC DST [SRC DST ...] [--dry]
python patch_entries.py CSV 0A undo
```
- `copy`: `SRC` is a file on disk (or another entry's name) and `DST` is the entry name to overwrite. Pairs can repeat.
- `--dry`: checks that everything fits and writes nothing.
- `undo`: restores the saved originals.

The new content must fit the destination's slot (the gap to the next entry). The destination's size field in the table
is updated. The first time a slot is patched, its original bytes are saved in ./patch_undo/. Patching more slots, or the same slot again, adds to that record and never overwrites a saved original, so undo always restores everything to stock.
### edit_strings.py
```
python edit_strings.py IN.iff OUT.iff "OLD=NEW" ["OLD2=NEW2" ...]
```
`OLD` must match a whole UTF-16 string in exactly one place, and `NEW` must be the same length or shorter (the string
pool is packed). Jersey names live in `roster.iff`; `droster.iff` has identical contents, so patch both. Pool
strings are stored once, so a rename may show up on more than one jersey.

### scan_iff.py
```
python scan_iff.py CSV 0A 0B PATTERN [PATTERN ...] [--hex] [--ctx N] [--max N] [--maxsize BYTES]
```
Decompresses every `.iff` and searches inside. Text is tried as ASCII, UTF-16BE and UTF-16LE, in the given, lower and
upper case; `--hex` takes raw bytes instead. `--ctx` is the context length (default 60), `--max` the most hits per
pattern per section (default 3), and `--maxsize` skips entries over that size (default 20,000,000). A full pass takes a
few minutes.

### iff2k.py
```
python iff2k.py info   FILE.iff
python iff2k.py unpack FILE.iff OUTDIR
python iff2k.py pack   FILE.iff OUTDIR NEW.iff
```
`info` lists sections, `unpack` writes `sec0.bin`, `sec1.bin`, ... decompressed, and `pack` rebuilds an `.iff` from them.
Sections you didn't change keep their original bytes.

## File format notes

**Archive.** `0A` and `0B` are one logical archive split at a size cap. Header magic `aa00b3bf`, alignment 0x800, 2
archives, 2,488 files. The table starts at `0xa8`, 16 bytes per entry (`zero, size, crc, offset/0x800`), sorted by CRC.
A file's CRC is `crc32(uppercase(name))`. The game finds files by hash, so replacing an entry's contents needs only
the bytes and the size field. Names in the CSV were reconstructed and checked against the stored hashes.

**IFF container.** Magic `ff3bef94`. Header size at `0x04`, total size at `0x08`. From `0x20` the header holds
pairs of 16-byte records: a pool record `(id, id, align, decompressed size)` followed by a section record
`(id, file offset, length, 0)`. Each section starts with a 20-byte sub-header: magic `0e4837c3`, decompressed size,
section length (stream plus the 20-byte header), section id, and a window-size parameter `B` (9 to 13).

**Compression.** LZ77. A flag byte covers 8 items, low bit first (1 = match). A literal is one byte. A match is a
big-endian 16-bit value with length = `(x >> B) + 3` and distance = `x & (2^B - 1)`. The game's own streams **never use
overlapping matches** (distance is always at least the length). The tools follow that rule; an earlier version that
produced overlapping matches crashed the game with an "Unknown Pointer" error.

**Textures.** GX CMPR: 8x8 tiles, each of four 4x4 blocks (two RGB565 colors plus 2-bit indices). Mip levels follow
the top level. The small section of each jersey file is a GX display list (BP register writes) with relocation data.

## Known limits

- The 131,072-byte block in main jersey files is not decoded and is left untouched.
- Replacement files must fit their slot. Textures re-encoded by these tools have come out smaller than the originals.
  The disc image itself is nearly full, so growth anywhere else is limited.
- Texture formats other than CMPR are not decoded, so most non-jersey images won't render.
- Other parts of a uniform (gloves, helmets, goalie equipment, etc.) are not yet decoded.

## License

Released into the public domain under [The Unlicense](https://unlicense.org/). See `LICENSE`.
