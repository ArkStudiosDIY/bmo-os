#!/usr/bin/env python3
"""Copy ROMs/BIOS from an accessible Batocera userdata directory. Never deletes source."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time

MAP = {'nes':'nes', 'snes':'snes', 'gb':'gb', 'gbc':'gbc', 'gba':'gba',
       'megadrive':'megadrive', 'genesis':'megadrive', 'psx':'psx'}

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()

def copy_tree(src, dst, records):
    if not src.is_dir(): return
    source_root = src.resolve()
    for path in src.rglob('*'):
        if not path.is_file() or not path.resolve().is_relative_to(source_root): continue
        target = dst / path.relative_to(src)
        if target.exists():
            records.append({'source':str(path), 'target':str(target), 'status':'skipped-existing'})
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(target.name + '.bmo-partial')
        shutil.copy2(path, temp)
        checksum = digest(path)
        if digest(temp) != checksum: raise IOError('Verification failed: ' + str(path))
        temp.replace(target)
        records.append({'source':str(path), 'target':str(target), 'status':'copied', 'sha256':checksum})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('userdata', type=Path, help='directory containing roms, bios, saves')
    parser.add_argument('--destination', type=Path, default=Path.home()/'BMO')
    args = parser.parse_args()
    src, dst = args.userdata.resolve(), args.destination.resolve()
    if not (src/'roms').is_dir(): parser.error('Select Batocera userdata, containing a roms folder.')
    if src == dst or src.is_relative_to(dst) or dst.is_relative_to(src):
        parser.error('Source and destination must be separate directory trees.')
    records = []
    dst.mkdir(parents=True, exist_ok=True)
    for old, new in MAP.items(): copy_tree(src/'roms'/old, dst/'roms'/new, records)
    copy_tree(src/'bios', dst/'bios', records)
    # Do not silently assign Batocera states to a different RetroArch core/version.
    copy_tree(src/'saves', dst/'batocera-saves-original', records)
    report = dst/('import-report-' + str(time.time_ns()) + '.json')
    report.write_text(json.dumps(records, indent=2))
    print('Copied:', sum(r['status']=='copied' for r in records), 'files. Report:', report)
    print('Archives need extracting. Saves retained in batocera-saves-original; see START-HERE.md.')

if __name__ == '__main__': main()
