#!/usr/bin/env python3
"""Pull and replace the board ads in the rink_<team>.iff files, one arena at a time. There is no default arena.

Folder layout (relative to where you run it; override with --export-dir / --import-dir):
  export/iff_files/        the extracted rink_*.iff files (input for both commands)
  export/<team>/           that team's ad PNGs + ads_manifest.json (written by "export")
  import/<team>/           your edited PNGs for that team (copy over the exported ones, same filenames)
  import/iff_files/        the patched rink_<team>.iff files (written by "import"; menu option "patch .iff files" takes them)

  python ads.py export TEAM [TEAM ...] | all  [--export-dir DIR]
      Writes each arena's five ad textures as PNGs into export/<team>/. "all" does every rink file whose ads are
      found at the known offsets and lists the ones that are not.

  python ads.py import [--import-dir DIR] [--export-dir DIR]
      For every folder import/<team>/, re-encodes the PNGs that differ from what export wrote and writes
      import/iff_files/rink_<team>.iff. PNGs you did not change keep their original bytes (CMPR is lossy).
      Teams without an import folder are not touched.

Each arena is checked before it is used: every ad region must look like a real texture followed by its half-size mip
(the same test find_textures.py uses). An arena that fails is skipped and the run exits 1.
Keep each PNG's filename and size.

Needs tex_region.py, cmpr.py and iff2k.py in the same folder, plus numpy and Pillow."""
import hashlib, json, subprocess, sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, here)
import numpy as np
import cmpr

SECTION = 1
# (offset, width, height, mips, png name)
ADS = [
    (0x665c0, 256, 128, 9, 'ad1.png'),
    (0x6bb80, 256, 256, 9, 'ad2.png'),
    (0x8f080, 128, 256, 9, 'ad3_lines.png'),
    (0x94640, 128, 256, 9, 'ad4.png'),
    (0x99c00, 256, 256, 9, 'ad5_bench.png')
]
THRESHOLD = {(256, 128): 2.0, (256, 256): 2.0, (128, 256): 4.0}   # same cutoffs as find_textures.py
MANIFEST = 'ads_manifest.json'
TEX_REGION = here / 'tex_region.py'
ns = cmpr._iff2k()


def section_raw(path):
    try:
        secs = ns['sections'](Path(path).read_bytes())
    except AssertionError:      # not a readable .iff
        return b''
    return secs[SECTION][3] if len(secs) > SECTION else b''


def tile_means(raw):
    n = len(raw) // 32
    d = cmpr.decode_texture(14, raw[:n * 32], 8, 8 * n)[..., :3]
    return d.reshape(n, 64, 3).astype(np.float32).mean(1)


def problems(raw):
    """names of the ads whose region does not look like a texture followed by its half-size mip"""
    bad = []
    for o, w, h, m, name in ADS:
        n0, n1 = cmpr.tex_bytes(14, w, h, 1), cmpr.tex_bytes(14, w // 2, h // 2, 1)
        if o + cmpr.tex_bytes(14, w, h, m) > len(raw):
            bad.append(name)
            continue
        M = tile_means(bytes(raw[o:o + n0 + n1]))
        tw, th = w // 8, h // 8
        exp = M[:tw * th].reshape(th // 2, 2, tw // 2, 2, 3).mean((1, 3))
        act = M[tw * th:].reshape(th // 2, tw // 2, 3)
        if float(np.abs(exp - act).mean()) >= THRESHOLD[(w, h)]:
            bad.append(name)
    return bad


def spec(ad, folder):
    off, w, h, mips, name = ad
    return f'{off:#x}:{w}x{h}:{mips}={Path(folder) / name}'


def sha(path):
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f'failed: {" ".join(map(str, cmd))}\n{r.stdout}{r.stderr}')
    return r.stdout


def export_ads(export, teams):
    export = Path(export)
    rinks = export / 'iff_files'
    if teams == ['all']:
        teams = [p.stem[len('rink_'):] for p in sorted(rinks.glob('rink_*.iff'))]
        if not teams:
            sys.exit(f'no rink_*.iff files in {rinks}; extract them first')
    skipped = []
    for team in teams:
        src = rinks / f'rink_{team}.iff'
        if not src.is_file():
            sys.exit(f'{src} not found; extract the rink files into {rinks} first')
        bad = problems(section_raw(src))
        if bad:
            skipped.append((src.name, bad))
            continue
        folder = export / team
        folder.mkdir(parents=True, exist_ok=True)
        run([sys.executable, TEX_REGION, 'export', src, SECTION] + [spec(a, folder) for a in ADS])
        (folder / MANIFEST).write_text(json.dumps({a[4]: sha(folder / a[4]) for a in ADS}, indent=1))
        print(f'{team}: wrote {len(ADS)} ad PNGs to {folder}')
    for name, bad in skipped:
        print(f'SKIPPED {name}: no texture found at the known offset for {", ".join(bad)}')
    if skipped:
        sys.exit(1)


def import_ads(imp, export):
    imp, export = Path(imp), Path(export)
    rinks, out = export / 'iff_files', imp / 'iff_files'
    teams = sorted(d.name for d in imp.iterdir() if d.is_dir() and d.name != 'iff_files') if imp.is_dir() else []
    if not teams:
        sys.exit(f'no team folders in {imp} (expected {imp / "<team>"})')
    out.mkdir(parents=True, exist_ok=True)
    done, problems_found = [], []
    for team in teams:
        src = rinks / f'rink_{team}.iff'
        mf = export / team / MANIFEST
        if not src.is_file():
            problems_found.append(f'{team}: {src} not found')
            continue
        if not mf.is_file():
            problems_found.append(f'{team}: {mf} not found; run "ads.py export {team}" first')
            continue
        manifest = json.loads(mf.read_text())
        changed = [a for a in ADS if (imp / team / a[4]).is_file() and sha(imp / team / a[4]) != manifest[a[4]]]
        if not changed:
            print(f'{team}: no PNG changed; skipped')
            continue
        bad = problems(section_raw(src))
        if bad:
            problems_found.append(f'{team}: no texture found at the known offset for {", ".join(bad)}')
            continue
        run([sys.executable, TEX_REGION, 'import', src, out / src.name, SECTION] + [spec(a, imp / team) for a in changed])
        print(f'{team}: ' + ', '.join(a[4] for a in changed))
        done.append(team)
    print(f'patched {len(done)} rink files into {out}')
    for p in problems_found:
        print(f'PROBLEM {p}')
    if problems_found:
        sys.exit(1)
    if not done:
        sys.exit('nothing to do')


def opt(a, name, default):
    if name in a:
        i = a.index(name)
        if i + 1 >= len(a):
            sys.exit(__doc__)
        v = a[i + 1]
        del a[i:i + 2]
        return v
    return default


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ('export', 'import'):
        sys.exit(__doc__)
    mode, a = a[0], a[1:]
    export = opt(a, '--export-dir', 'export')
    imp = opt(a, '--import-dir', 'import')
    if mode == 'export':
        if not a or ('all' in a and len(a) > 1):
            sys.exit(__doc__)
        export_ads(export, a)
    elif a:
        sys.exit(__doc__)
    else:
        import_ads(imp, export)


if __name__ == '__main__':
    main()
