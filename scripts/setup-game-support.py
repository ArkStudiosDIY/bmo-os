#!/usr/bin/env python3
"""Install official ARM64 cores and controller profiles; never downloads game ROMs."""
from pathlib import Path
import hashlib
import io
import json
import urllib.request
import zipfile

home=Path.home()
cores=home/'.config/retroarch/cores';cores.mkdir(parents=True,exist_ok=True)
records=[]
# RetroArch builds its capability catalog from the selected core directory.
# Keep system cores visible beside downloaded cores, so save-state metadata is
# available for both mGBA and melonDS DS without duplicating installed binaries.
for directory in [Path('/usr/lib/aarch64-linux-gnu/libretro'),Path('/usr/lib/libretro')]:
    for source in directory.glob('*_libretro.so'):
        link=cores/source.name
        if not link.exists():link.symlink_to(source)
for name in ('melondsds','gambatte','pcsx_rearmed'):
    target=cores/(name+'_libretro.so')
    if target.exists():continue
    url='https://buildbot.libretro.com/nightly/linux/aarch64/latest/'+target.name+'.zip'
    raw=urllib.request.urlopen(url,timeout=45).read()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:binary=archive.read(target.name)
    if not binary.startswith(b'\x7fELF'):raise ValueError('Unexpected core format')
    target.write_bytes(binary)
    records.append({'core':name,'url':url,'sha256':hashlib.sha256(binary).hexdigest()})
profiles=home/'.config/retroarch/autoconfig';profiles.mkdir(parents=True,exist_ok=True)
url='https://github.com/libretro/retroarch-joypad-autoconfig/archive/refs/heads/master.zip'
raw=urllib.request.urlopen(url,timeout=45).read();count=0
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    for name in archive.namelist():
        parts=Path(name).parts[1:]
        if not parts or '..' in parts:continue
        if name.endswith('.cfg') and parts[0] in ('udev','sdl2','linuxraw'):
            target=profiles.joinpath(*parts)
            if not target.exists():target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read(name))
            count+=1
        elif len(parts)==1 and ('COPYING' in parts[0] or 'LICENSE' in parts[0]):
            (profiles/parts[0]).write_bytes(archive.read(name))
config=home/'.config/bmo';config.mkdir(parents=True,exist_ok=True)
options=config/'core-options.cfg'
if not options.exists():
    options.write_text('melonds_sysfile_mode = "builtin"\nmelonds_jit_enable = "enabled"\nmelonds_touch_mode = "touch"\nmelonds_screen_layout1 = "left-right"\nmelonds_number_of_screen_layouts = "1"\nmelonds_show_bios_warnings = "disabled"\nmelonds_show_current_layout = "disabled"\nmelonds_threaded_renderer = "enabled"\n',encoding='utf-8',newline='\n')
(config/'game-support-sources.json').write_text(json.dumps(records,indent=2),encoding='utf-8',newline='\n')
print('ARM64 game cores ready; controller profiles:',count)
