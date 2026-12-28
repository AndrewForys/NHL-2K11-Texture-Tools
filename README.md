# NHL 2K11 (Wii) Texture Tools

Command-line tools for extracting, viewing and replacing textures in the Wii
version of NHL 2K11, plus the file-format notes they are built on.

> **You need your own copy of the game.** This project contains no game data. It does not include any part of the
> disc, and it does not help you obtain one. Make the disc image from a copy you legally own.
> This is an unofficial fan project and is not affiliated with or endorsed by 2K, Visual Concepts or the NHL.
> Please don't share modified discs or extracted game files.

## AI Use Notice
These tools were developed with Anthropic Claude. Claude analyzed the file formats from data I extracted from my own copy of the game,  wrote much of the underlying code, and aided in drafting this documentation.
I directed the project, supplied the game files and Dolphin memory dumps, ran every script, tested results in Dolphin, and wrote the primary wrapper function `NHL_2K11_texture_tool.py`.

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
| `nhl2k11_table.csv` | Table of all 2,488 archive entries: CRC32 hash, offset, size, and the file name where known (2,084 names recovered). |
| `jersey_map.csv` | Reference list of every team's jersey files |
| **`scripts/`** | *Helper scripts. All files below live in this folder.* |
| &nbsp;&nbsp;&nbsp;↳ `ads.py` | 	Exports and replaces the five board ad textures in the `rink_<team>.iff` files, one arena at a time. |
| &nbsp;&nbsp;&nbsp;↳ `cmpr.py` | GX CMPR (DXT1-style) texture decoder and encoder. Library only. |
| &nbsp;&nbsp;&nbsp;↳ `csv_utils.py` | A set of utility functions for working with CSV files. |
| &nbsp;&nbsp;&nbsp;↳ `extract_entries.py` | Copies entries out of `0A`/`0B` into separate files. |
| &nbsp;&nbsp;&nbsp;↳ `iff2k.py` | Core library and tool: reads, decompresses and rebuilds `.iff` files. |
| &nbsp;&nbsp;&nbsp;↳ `patch_entries.py` | Writes new files into the slots in `0A`, with undo. |
| &nbsp;&nbsp;&nbsp;↳ `render_iff.py` | Renders the textures in an `.iff` to PNG. |
| &nbsp;&nbsp;&nbsp;↳ `survey_iff.py` | Finds the format and size of every texture in .iff files (or straight from the archive) and can render contact sheets. |
| &nbsp;&nbsp;&nbsp;↳ `tex_import.py` | Builds a new `.iff` from edited PNGs. |
| &nbsp;&nbsp;&nbsp;↳ `tex_region.py` | Exports and replaces a CMPR texture at a known position inside an .iff. Used by ads.py. |


## Before you start

Folder layout. The tool uses relative paths, so keep everything in one folder and run it from there:
```
NHL-2K11-Texture-Tools/
├── NHL_2K11_texture_tool.py
├── nhl2k11_table.csv
├── jersey_map.csv
├── 0A                  (your extracted copy of DATA/files/0A)
├── export/             (created on run)
│   ├── iff_files/      extracted .iff files
│   └── <team>/         exported board ads, one folder per team
├── import/             (created on run)
│   ├── iff_files/      rebuilt .iff files, ready to patch
│   └── <team>/         your edited board ads, one folder per team
├── patch_undo/         (created on the first patch)
└── scripts/            (all helper scripts)
```

Back up 0A. Option 3 modifies 0A in place. Keep a separate copy of the original before you start.

Keep this tool's folder separate from Dolphin's extracted game directory so that `export/`, `import/`, and `patch_undo/` don't end up inside the game files.

## Quick start: How to use `NHL_2K11_texture_tool.py`

```
1 - Extract and render textures
2 - Repack textures into .iff files
3 - Patch .iff files into 0A
4 - Revert 0A to original state
5 - Cleanup exported files
q - Exit
```
Options 1 and 2 each ask which kind of texture to work on: (1) jerseys, ice, and zamboni textures, or (2) rink board ads (driven by per-team folders). Option 3 patches whatever is in import/iff_files/, whichever kind it came from.

### `1 - Extract and render textures`

#### `1 - Jerseys, ice, and zamboni textures`
First choose how `textures.csv` is handled: append to the existing file (Enter), start a new one (`n`), or skip CSV output (`s`). Then enter the names of the textures (found in nhl2k11_table.csv or jersey_map.csv) you want to extract.

Examples:
```
Enter the names of the textures to extract (space-separated): uniform_buf_home uniform_base_buf_home uniform_frontend_buf_home
```
```
Enter the names of the textures to extract (space-separated): uniform*bos_home
```

#### `2 - Rink board ads`
Enter team abbreviations (the part after rink_, e.g. ana buf car) or all. This extracts the matching `rink_<team>.iff` files and writes the five ad textures of each team to `export/<team>/`

Each team folder also gets an ads_manifest.json, which the tool uses to tell which PNGs you changed. A team whose ad textures are not at the expected positions is skipped and listed.
___

### `2 - Repack jersey textures into .iff files`

#### `1 - Jerseys, ice, and zamboni textures`
Before choosing this option:
1. Put your edited PNGs in `import/`. They can have any file names, but each image must have the same dimensions as the original (jerseys are 1024x1024, with the elements in the same positions as the original)
2. Open `export/textures.csv` and replace the PNG names in the **second (and third) columns** with your files' names. The second column is texture 0 (the atlas, or the base layout for base files) and the third is texture 1 (the green element map, left empty for base files). The first column, the texture name, tells the tool which .iff to rebuild and which slot in `0A` to replace, so don't change it.
3. Delete the rows of any textures you aren't replacing.

This command will build .iff files even if they won't fit back into the game. The output will tell you the size difference between the original and new file; **it must be negative to patch into `0A`**.

#### `2 - Rink board ads`
Before choosing this option:
1. For each team you want to change, create `import/<team>/` (e.g. `import/bos/`) and copy the ad PNGs you edited into it from `export/<team>/`.
2. Keep each file's name and size. Ads you don't copy keep their original bytes.

Every `import/<team>/` folder is processed in one run. A team whose PNGs are unchanged is skipped, and a team that fails the ad-position check is listed. The rebuilt files are written to `import/iff_files/rink_<team>.iff`. Different teams can have different ads; each arena file holds its own copy. 
___

### `3 - Patch .iff files into 0A`
Patches the .iff files in `export/iff_files` into `0A`

1. Runs a dry run to check that every new file fits its slot in `0A`. If any file fails, **nothing is patched**.
2. Writes the new files into `0A`. The original bytes are saved in `patch_undo/`.

The dry run will fail on the first .iff file that does not fit.
You can repack and patch several times in a row. Each slot's original bytes are saved the first time it's patched, so option 3 always returns to the stock files.
Everything in import/iff_files/ is patched each time, including files from earlier runs. Delete files from that folder that you no longer want patched.
___

### `4 - Revert 0A to original state`
Restores every slot patched by option 3 to its original bytes and size, then removes `patch_undo/`. This returns `0A` to stock, however many times you patched. It can't undo just the latest patch.

If there's nothing to revert, the tool tells you and does nothing.
___

### 5 - Cleanup exported files

Deletes files from `export/`. Choices: exported images, exported .iff files, textures.csv, the ad folders (`export/<team>/`), or all of them. Your edited files in import/ are never touched.
___

### `q - Exit`
Closes the tool. Nothing is changed.
___

## What the files are

Entry names in the archive follow a pattern: a kind prefix, then a team code or a variant. The groups this tool works with:

|File name|Contents|Used for|
|-|-|-|
|`uniform_<team>_<kind>.iff`|Jersey main file. **Texture 0**: colored element atlas (logos, numbers, letters, patches). **Texture 1**: the same layout as a solid-green element map. A 131,072-byte extra block (not decoded) follows.|In game|
|`uniform_base_<team>_<kind>.iff`|Jersey base. One texture: the sweater layout (body, sleeves, stripes) in the jersey's colors. Retro jeresy sets have their front logo directly on this texture.|In game and team select screen|
|`uniform_frontend_<team>_<kind>.iff`|Jersey front end. The same two textures as the main file.|Team select screen|
|`ice_<team>_playoffs.iff`|One 256x1024 CMPR texture (11 mips): the painted ice (arena logo, league logos, board trim, circles and lines). The mini arena's ice is 256x256.|Quick games, regular season and playoff games in season/franchise mode|
|`ice_<team>_finals.iff`|Same as above|Stanley Cup Finals in season/franchise mode|
|`rink_<team>.iff`|Section 0: display lists (and geometry, not decoded). Section 1: the arena textures: boards, glass, benches, penalty box, hockey tape, goal-light flares, ice scratches, commentators at ice level, and the five board ad textures.|All modes|
|`logo_<team>.iff`|One 256x256 CI8 texture (9 mips) with its 512-byte palette stored after the image data.|Scorebug and stadium intros|
|`zamboni_team_<team>.iff`|Zamboni textures.|Everywhere the zamboni appears|

`<team>` is the three-letter team code (ana, bos, buf, ...). Arena variants use other codes: als (All-Stars), mini, game, crt01-crt03 (Create-a-Team), skill, wcl09, wcl10, int. nhl2k11_table.csv has every entry name the tool knows, and 404 entries have no recovered name yet (they appear by their CRC).

Kinds of jersey include `home`, `away`, `alt`, `mii`, retro sets such as `cl93_home` / `cl93_away`, Winter Classic sets such as
`wc08_alt`, and `crt_*` files. The `crt_*` files are recolorable Create-a-Team templates (red/green/blue zone
masks tinted at run time), not real team jerseys. `jersey_map.csv` lists every team and kind with its hashes and sizes.

## Script reference (for use with individual helper scripts)

### ads.py
```
python ads.py export TEAM [TEAM ...] [--export-dir DIR]
python ads.py export all             [--export-dir DIR]
python ads.py import                 [--import-dir DIR] [--export-dir DIR]
```
Works on the five board ad textures inside `rink_<team>.iff`. There is no default arena: you name each team.

- `export`: reads `export/iff_files/rink_<team>.iff` and writes the ad PNGs and `ads_manifest.json` into `export/<team>/`. all does every `rink_*.iff` in `export/iff_files`.
- `import`: for every `import/<team>/` folder, re-encodes the PNGs that differ from the export and writes `import/iff_files/rink_<team>.iff`. PNGs you didn't change keep their original bytes, because CMPR is lossy.
- Each arena is checked before use: every ad region must look like a texture followed by its half-size mip level. An arena that fails is skipped and the run exits 1.

The ad positions (section 1 of the rink file) are fixed in the ADS list at the top of the script. Needs tex_region.py, cmpr.py and iff2k.py in the same folder.

### extract_entries.py
```
python extract_entries.py CSV 0A 0B OUTDIR NAME [NAME ...]
```
- `CSV`: `nhl2k11_table.csv`.
- `0A`: path to the extracted `0A`.
- `0B`: path to `0B`, or `-` if you don't have it.
- `OUTDIR`: output folder (created if missing; `.` for the current one).
- `NAME`: an entry name from the CSV (the `.iff` ending is optional) or an 8-digit CRC. Several allowed.

Prints `NAME: not in table` for names it can't find.

### iff2k.py
```
python iff2k.py info   FILE.iff
python iff2k.py unpack FILE.iff OUTDIR
python iff2k.py pack   FILE.iff OUTDIR NEW.iff
```
`info` lists sections, `unpack` writes `sec0.bin`, `sec1.bin`, ... decompressed, and `pack` rebuilds an `.iff` from them.
Sections you didn't change keep their original bytes.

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

### render_iff.py
```
python render_iff.py [--auto] FILE.iff [FILE2.iff ...]
```
Writes `FILE_tex0.png` (and `_tex1.png` if there is a second texture) next to each input. Takes `.iff` file
paths, not entry names. Without `--auto` it assumes 1024x1024 CMPR jersey textures. With `--auto` the width, height, format and texture count are read from the file's display list, which handles logos, ice, zambonis and other non-jersey files. For each input it prints one tab-separated line on stdout: file, number of PNGs written, then the PNG paths.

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

### survey_iff.py
```
python survey_iff.py files   OUTDIR FILE.iff [FILE2.iff ...] [--png] [--sheet]
python survey_iff.py archive CSV 0A 0B OUTDIR PATTERN [PATTERN ...] [--png] [--sheet] [--maxsize BYTES]
```
Lists the format and size of every texture in the given files, or in archive entries matching `PATTERN` (wildcards allowed; `*` is everything, including unnamed entries listed by CRC). `--png` writes each texture's top level and `--sheet` writes labelled contact sheets of thumbnails.

### tex_import.py
```
python tex_import.py ORIG.iff NEW.iff N=image.png [N=image.png]
python tex_import.py ORIG.iff --list
```
- `ORIG.iff`: the original extracted file.
- `NEW.iff`: the file to write.
- `N=image.png`: texture number `N` (matching the `_texN` names) and its replacement. The image must be exactly the size `--list` shows.
- `--list`: prints the texture layout and writes nothing.

Mip levels are regenerated from your image. Sections you didn't change (such as the display list) are copied from the original byte for byte. Typical run time is a few seconds for a base file and about 15 seconds for a main file. Texture layouts: the base file has one 1024x1024 texture with 11 mip levels; main and frontend have two 1024x1024 textures with 6 mip levels each. For any other file, the sizes and mip counts are read from the file's display list, provided every texture in it is CMPR (for example the ice files, `ice_<team>_playoffs` and `ice_<team>_finals`, hold one 256x1024 texture with 11 mips). Logo files (one 256x256 CI8 texture with a 512-byte palette) are also supported: the image is converted to a 256-colour palette and the palette is rewritten. An image with 256 colours or fewer, such as an exported logo you only retouched, is stored exactly; an image with more colours is reduced. Files with other texture formats are refused.

### tex_region.py
```
python tex_region.py export FILE.iff SECTION OFFSET:WxH:MIPS=OUT.png [...]
python tex_region.py import ORIG.iff NEW.iff SECTION OFFSET:WxH:MIPS=IN.png [...]
```
Exports or replaces a CMPR texture at a known byte offset inside a section of an `.iff`, for files whose layout can't be read from the display list. `import` re-encodes the PNG (it must be exactly WxH) with freshly generated mips; every other byte, and every section that doesn't change, is kept as it was.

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
- Replacement files must fit their slot. Textures re-encoded by these tools have come out smaller than the originals. The disc image itself is nearly full, so growth anywhere else is limited.
- Importing handles CMPR textures and single-texture 256x256 CI8 files (logos). `tex_region.py` handles CMPR only. Other formats (I8, IA8, RGB565, other CI8 layouts) can be rendered with `render_iff.py --auto` where the file's display list describes them, but not imported.
- The board ads are located by fixed offsets. A rink file whose ads are not at those offsets fails the position check and is skipped.
- Other parts of a uniform (gloves, helmets, goalie equipment, etc.) are not yet decoded.

## License

Released into the public domain under [The Unlicense](https://unlicense.org/). See `LICENSE`.
