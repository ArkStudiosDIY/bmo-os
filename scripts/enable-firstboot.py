#!/usr/bin/env python3
"""Enable BMO in Imager's cloud-init user-data, preserving customization fields.
Run on the preparation PC after flashing, before the Pi's first boot. Requires PyYAML.
"""
import argparse
from pathlib import Path
import shutil
import re
import yaml

COMMAND = ['bash', '/boot/firmware/bmo-os/scripts/firstboot.sh', '--register']

def enable(boot):
    boot = Path(boot)
    for filename in ('config.txt', 'cmdline.txt', 'user-data', 'bmo-os/scripts/firstboot.sh'):
        if not (boot / filename).is_file():
            raise ValueError('Missing ' + filename + '. Finish flashing current Raspberry Pi OS and copy bmo-os first.')
    path = boot / 'user-data'
    original = path.read_text(encoding='utf-8-sig')
    if not original.startswith('#cloud-config'):
        raise ValueError('Unexpected user-data format. No first-boot settings changed.')
    data = yaml.safe_load(original)
    if not isinstance(data, dict): raise ValueError('Expected cloud-config mapping.')
    # Prefer Imager's chosen account rather than assuming its numeric UID.
    account = data.get('user')
    selected = account.get('name') if isinstance(account, dict) else None
    if not selected:
        names = [u.get('name') for u in data.get('users', []) if isinstance(u, dict) and u.get('name')]
        if len(names) == 1: selected = names[0]
    if selected:
        if not isinstance(selected, str) or not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_-]{0,31}\$?', selected):
            raise ValueError('Unexpected account name. No first-boot configuration changed.')
        (boot / 'bmo-firstboot-user').write_text(selected + '\n', encoding='utf-8', newline='\n')
    commands = data.setdefault('runcmd', [])
    if not isinstance(commands, list): raise ValueError('Unexpected runcmd format.')
    if COMMAND in commands: return False
    commands.append(COMMAND)
    # Round-trip and assert all pre-existing fields/commands survive unchanged.
    updated = '#cloud-config\n' + yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    checked = yaml.safe_load(updated)
    if checked != data: raise ValueError('Configuration verification failed.')
    backup = boot / 'user-data.bmo-backup'
    if not backup.exists(): shutil.copy2(path, backup)
    temporary = boot / 'user-data.bmo-new'
    temporary.write_text(updated, encoding='utf-8', newline='\n')
    temporary.replace(path)
    return True

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('boot_partition', type=Path)
    args = parser.parse_args()
    changed = enable(args.boot_partition)
    print('Automatic BMO first-boot installation enabled.' if changed else 'Already enabled.')
