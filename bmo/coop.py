"""Private LAN sessions with independent emulated Nintendo DS consoles."""
from pathlib import Path
import re

PORT=55435

def configured(text,values):
    for key,value in values.items():
        if isinstance(value,Path):value=value.as_posix()
        if '\n' in str(value) or '"' in str(value):raise ValueError('Invalid configuration value')
        line=f'{key} = "{value}"\n'
        pattern=r'(?m)^'+re.escape(key)+r'\s*=.*\n?'
        text=re.sub(pattern,lambda _:line,text) if re.search(pattern,text) else text+'\n'+line
    return text

def session_config(base,folder,nickname):
    base=Path(base);folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    text=base.read_text(encoding='utf-8')
    match=re.search(r'(?m)^core_options_path\s*=\s*"([^"]+)"',text)
    options=Path(match[1]) if match else base.parent/'core-options.cfg'
    options_text=options.read_text(encoding='utf-8') if options.exists() else ''
    options_text=configured(options_text,{'melonds_mac_address_mode':'from-username'})
    (folder/'core-options.cfg').write_text(options_text,encoding='utf-8')
    values={'core_options_path':folder/'core-options.cfg','netplay_nickname':nickname,
        'netplay_public_announce':'false','netplay_nat_traversal':'false',
        'netplay_use_mitm_server':'false','netplay_ip_port':str(PORT),
        'netplay_start_as_spectator':'false','netplay_allow_pausing':'false',
        'netplay_password':'','netplay_spectate_password':'',
        'pause_nonactive':'false','menu_pause_libretro':'false',
        'rewind_enable':'false','run_ahead_enabled':'false',
        'savestate_auto_load':'false','config_save_on_exit':'false',
        'cheevos_enable':'false'}
    target=folder/'retroarch.cfg'
    target.write_text(configured(text,values),encoding='utf-8')
    return target

def netplay_arguments(hosting,peer='bmo.local'):
    if not hosting and (not peer.strip() or any(char.isspace() for char in peer)):
        raise ValueError('Enter BMO’s network name or local IP address.')
    return (['--host'] if hosting else ['--connect',peer.strip()])+['--port',str(PORT)]
