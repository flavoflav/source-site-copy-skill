#!/usr/bin/env python3
"""keep.py <target.json> <new-file> <suffix> [--force]

Put a freshly captured file in place WITHOUT destroying someone else's work. A
target these scripts did not write, or that was edited since, is kept; the new
result goes to <target>.<suffix>.json beside it. --force replaces it after
saving a .bak copy. nav_capture.sh calls this; sitemap.py imports place().
"""
import hashlib, json, shutil, sys
from pathlib import Path

STATE = Path('recon/.written.json')

def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def place(target, text, suffix, force=False):
    path = Path(target)
    try: state = json.loads(STATE.read_text())
    except (OSError, ValueError): state = {}
    if path.exists() and path.read_text() != text and digest(path) != state.get(path.name):
        if not force:
            alt = path.with_suffix(f'.{suffix}.json'); alt.write_text(text)
            print(f'KEPT {path} (not written by this script, or edited since). New result: {alt}. Use --force to replace.')
            return False
        n = 1
        while (bak := path.with_suffix(f'.json.bak{n}')).exists(): n += 1
        shutil.copy2(path, bak); print(f'saved {bak}')
    path.write_text(text)
    state[path.name] = digest(path); STATE.write_text(json.dumps(state))
    print(f'wrote {path}')
    return True

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--force']
    if len(args) != 3: sys.exit(__doc__)
    place(args[0], Path(args[1]).read_text(), args[2], '--force' in sys.argv)
