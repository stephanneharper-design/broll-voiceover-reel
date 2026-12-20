#!/usr/bin/env python3
"""List the b-roll clips and make a dense, time-labelled frame sheet for each, to find clean windows.

Usage:  PY broll.py <project_dir> <b-roll folder or files...> [--every 0.5]

Writes <project>/broll.json  ({"b1": {"path", "duration", "width", "height", "fps", "hdr"}, ...})
and one sheet per clip in <project>/work/sheets/<id>.jpg (a frame every --every seconds, each labelled with
its time in the clip). Read each sheet to find:
  - clean windows: the action itself, steady, nothing set up
  - set-up moments to leave out: walking to or from the camera, reaching for or adjusting the phone, empty frames
Originals are only read, never moved or changed.
"""
import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

VIDEO = ('.mp4', '.mov', '.m4v', '.MP4', '.MOV', '.M4V')
MAX_TILES = 48


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('inputs', nargs='+')
    ap.add_argument('--every', type=float, default=0.5)
    a = ap.parse_args()
    proj = C.expand(a.project)
    sheets = os.path.join(proj, 'work', 'sheets')
    os.makedirs(sheets, exist_ok=True)

    files = []
    for p in a.inputs:
        p = C.expand(p)
        if os.path.isdir(p):
            files += sorted(f for f in glob.glob(os.path.join(p, '*')) if f.endswith(VIDEO))
        elif os.path.exists(p):
            files.append(p)
        else:
            print(f'WARNING: not found: {p}')
    if not files:
        sys.exit('No video files found.')

    font = os.path.join(C.FONTS, 'Inter-Bold.ttf').replace('\\', '/').replace(':', '\\:')
    clips = {}
    for i, f in enumerate(files, 1):
        cid = f'b{i}'
        info = C.probe(f)
        info['path'] = f
        clips[cid] = info
        step = max(a.every, info['duration'] / MAX_TILES)
        n = max(1, int(info['duration'] / step))
        cols = 8 if n > 24 else 6
        rows = -(-n // cols)
        vf = (f"fps=1/{step:.4f},scale=180:-2,"
              f"drawtext=fontfile='{font}':text='%{{eif\\:n*{step:.4f}\\:d}}.%{{eif\\:mod(n*{step * 10:.4f}\\,10)\\:d}}s'"
              f":x=6:y=6:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4,"
              f"tile={cols}x{rows}:padding=3:color=white")
        C.ffmpeg(['-i', f, '-vf', vf, '-frames:v', '1', '-q:v', '4', os.path.join(sheets, f'{cid}.jpg')])
        print(f"{cid:<4} {info['duration']:6.2f}s  {info['width']}x{info['height']}  {info['fps']}fps"
              f"{'  HDR' if info['hdr'] else ''}  frame every {step:.2f}s  {os.path.basename(f)}", flush=True)
    C.save(os.path.join(proj, 'broll.json'), clips)
    print(f'OK broll.json ({len(clips)} clips), sheets in work/sheets/')


if __name__ == '__main__':
    main()
