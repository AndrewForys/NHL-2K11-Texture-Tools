# NHL 2K11 (Wii) Jersey Tools

Command-line tools for extracting, viewing and replacing the jersey textures (and some in-game text) in the Wii
version of **NHL 2K11**, plus the file-format notes they are built on.

> **You need your own copy of the game.** This project contains no game data. It does not include any part of the
> disc, and it does not help you obtain one. Make the disc image from a copy you legally own.
> This is an unofficial fan project and is not affiliated with or endorsed by 2K, Visual Concepts or the NHL.
> Please don't share modified discs or extracted game files. Share your edited PNGs and notes instead.

## AI Use Notice
These tools were developed with Anthropic Claude. Claude analyzed the file formats from data I extracted from my own copy of the game, 
wrote much of the code, and drafted this documentation. I directed the project, supplied the game files and a Dolphin memory dump, ran every script, and tested results in Dolphin.

Modules primarily written by me contain attribution in their top docstring.

## What you need

- Python 3.10 or newer, with `pip install numpy pillow`.
- An extracted copy of the disc's `DATA/files/0A`. Dolphin's "Extract Entire Disc" or
  [Wiimm's ISO Tools](https://wit.wiimm.de/wit) `wit extract` both work.
- [Dolphin](https://dolphin-emu.org/) to test changes. It can load an extracted folder directly.
- To build a disc image from the modified files: `wit`.

`0A` must be exactly 2,146,435,072 bytes. The patcher refuses anything else.

## File -- What it is 
| File | Description |
|------|-------------|
| `nhl2k11_table.csv` | Table of all 2,488 archive entries: CRC32 hash, offset, size, and the file name where known (1,781 names recovered). |
| `jersey_map.csv` | 	Reference list of every team's jersey files |
| `texture_extractor.py` | All-in-one tool utilizing `extreact_entires.py` and `render_iff.py` to extract a texture from `0A` and create a `.png`. |
| **`scripts/`** | *Helper scripts. All files below live in this folder.* |
| &nbsp;&nbsp;&nbsp;↳ `cmpr.py` | GX CMPR (DXT1-style) texture decoder and encoder. Library only. |
| &nbsp;&nbsp;&nbsp;↳ `extract_entries.py` | Copies entries out of `0A`/`0B` into separate files. |
| &nbsp;&nbsp;&nbsp;↳ `iff2k.py` | Core library and tool: reads, decompresses and rebuilds `.iff` files. |
| &nbsp;&nbsp;&nbsp;↳ `render_iff.py` | Renders the textures in an `.iff` to PNG. |
| &nbsp;&nbsp;&nbsp;↳ `tex_import.py` | Builds a new `.iff` from edited PNGs. |
| &nbsp;&nbsp;&nbsp;↳ `patch_entries.py` | Writes new files into the slots in `0A`, with undo. |
| &nbsp;&nbsp;&nbsp;↳ `edit_strings.py` | Renames text inside an `.iff` (same length or shorter). |
| &nbsp;&nbsp;&nbsp;↳ `scan_iff.py` | Searches inside the decompressed contents of every `.iff`. |
| &nbsp;&nbsp;&nbsp;↳ `csv_utils.py` | A set of utility functions for creating and populating CSV files. |

## Quick start: replace one jersey

Example: Buffalo's Home jersey. **Work on a copy of `0A`**.

**1. Extract and render the three jersey files.** Each jersey kind has three.
```
Run texture_extractor.py, then enter the names of the files you want to extract (names can be found in either of the csv files.)
e.g. uniform_buf_home uniform_base_buf_home uniform_frontend_buf_home
```

Each file gets `_tex0.png` and, for main and frontend, `_tex1.png`. See "What the three files are" below for what
each image is.

**2. Edit the PNGs** at the same size and layout (1024x1024). Keep elements in the same positions, because the
game's display list points at fixed spots in the sheet.

**3. Build the new files** (use the original extracted `.iff` as the first argument):
```
python tex_import.py export/uniform_base_buf_alt.iff import/base_alt_new.iff 0=import/my_base.png
python tex_import.py export/uniform_buf_alt.iff import/main_alt_new.iff 0=import/my_atlas.png 1=import/my_map.png
python tex_import.py export/uniform_frontend_buf_alt.iff import/front_alt_new.iff 0=import/my_atlas.png 1=import/my_map.png
```

**4. Dry-run the patch, then apply it.** All files go in one command:
```
python patch_entries.py nhl2k11_table.csv 0A copy import/base_alt_new.iff uniform_base_buf_alt import/main_alt_new.iff uniform_buf_alt import/front_alt_new.iff uniform_frontend_buf_alt --dry
```
If every line says "fits", run it again without `--dry`.

**5. Test in Dolphin** by loading the extracted folder. Check the select screen and an in-game view. Run `undo` to put
the originals back (see `patch_entries.py` below).

## What the three files are

Each jersey kind of each team is three files:

| File name | Contents | Used for |
|---|---|---|
| `uniform_<team>_<kind>.iff` (main) | Texture 0: colored **element atlas** (logos, numbers, letters, patches). Texture 1: the same layout as a solid-green **element map**. A 131,072-byte extra block (not decoded) follows. | In game |
| `uniform_base_<team>_<kind>.iff` | One texture: the **sweater layout** (body, sleeves, stripes) in the jersey's colors. | In game |
| `uniform_frontend_<team>_<kind>.iff` | The same two textures as the main file. | **Select screen** (the select screen does not use the main file) |

Kinds include `home`, `away`, `alt`, `mii`, retro sets such as `cl93_home` / `cl93_away`, Winter Classic sets such as
`wc08_alt`, and `crt_*` files. The `crt_*` files are recolorable **Create-a-Team templates** (red/green/blue zone
masks tinted at run time), not real team jerseys. `jersey_map.csv` lists every team and kind with its hashes and sizes.

## Script reference

### extract_entries.py
```
python extract_entries.py CSV 0A 0B OUTDIR NAME [NAME ...]
```
- `CSV`: `nhl2k11_table.csv`.
- `0A`: path to the extracted `0A`.
- `0B`: path to `0B`, or `-` if you don't have it.
- `OUTDIR`: output folder (must already exist; `.` for the current one).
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
is updated. Originals are saved in `./patch_undo/` in the folder you run it from, so run it from outside the extracted
tree. It refuses to patch while a patch is recorded; run `undo` first (the current version clears the record
automatically).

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

## Using the scripts together

A typical wrapper for one jersey runs `extract_entries.py`, `render_iff.py` (to export), then `tex_import.py` for each
file followed by a single `patch_entries.py` call (to import). Build all the files before patching, dry-run first, and
call `undo` before patching a second time. Always pass commands as a list to `subprocess` (for example
`subprocess.run([sys.executable, "script.py", ...])`) and run from a fixed working folder.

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

## License

Released into the public domain under [The Unlicense](https://unlicense.org/). See `LICENSE`.
