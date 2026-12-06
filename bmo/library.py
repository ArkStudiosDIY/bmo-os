"""Library discovery and command construction. No shell execution."""
from dataclasses import dataclass
from pathlib import Path
import json
import os
import shutil

SYSTEMS = {
    'nes': ('.nes', 'nestopia'),
    'snes': ('.sfc .smc', 'snes9x'),
    'gb': ('.gb', 'gambatte'),
    'gbc': ('.gbc', 'gambatte'),
    'gba': ('.gba', 'mgba'),
    'nds': ('.nds', 'melondsds'),
    'megadrive': ('.md .gen .bin', 'genesis_plus_gx'),
    'psx': ('.cue .chd .m3u .pbp', 'pcsx_rearmed'),
    'n64': ('.z64 .n64 .v64', 'mupen64plus_next'),
    'psp': ('.iso .cso .chd .pbp', 'ppsspp'),
}
WII_FORMATS = {'.iso', '.rvz', '.wbfs', '.gcz', '.wia'}
MEDIA = {'.mp4', '.mkv', '.webm', '.avi', '.mov', '.mp3', '.flac', '.ogg', '.wav', '.m4a'}
NATIVE = [('SuperTux', 'supertux2'), ('Mines', 'gnome-mines'),
          ('Sudoku', 'gnome-sudoku'), ('Chromium B.S.U.', 'chromium-bsu')]

@dataclass(frozen=True)
class Entry:
    title: str
    system: str
    path: Path

def safe_files(root, suffixes):
    root = Path(root).resolve()
    if not root.is_dir():
        return []
    return sorted((p for p in root.rglob('*') if p.is_file()
                   and p.suffix.lower() in suffixes
                   and p.resolve().is_relative_to(root)), key=lambda p: str(p).lower())

def games(root):
    entries = []
    for system, (extensions, _) in SYSTEMS.items():
        for p in safe_files(Path(root) / system, set(extensions.split())):
            entries.append(Entry(p.stem.replace('_', ' '), system.upper(), p))
    for p in safe_files(Path(root) / 'wii', WII_FORMATS):
        entries.append(Entry(p.stem.removesuffix('.nkit').replace('_', ' '), 'WII', p))
    # A cue or playlist owns its referenced discs: suppress duplicate disc entries.
    referenced = set()
    import re
    for entry in entries:
        if entry.path.suffix.lower() == '.m3u':
            for line in entry.path.read_text(errors='replace').splitlines():
                if line.strip() and not line.startswith('#'):
                    referenced.add((entry.path.parent / line.strip()).resolve())
        elif entry.path.suffix.lower() == '.cue':
            for name in re.findall(r'FILE\s+"([^"]+)"', entry.path.read_text(errors='replace'), re.I):
                referenced.add((entry.path.parent / name).resolve())
    return [e for e in entries if e.path.resolve() not in referenced]

def find_core(name, roots=None):
    if roots is None:
        roots = [Path('/usr/lib/aarch64-linux-gnu/libretro'), Path('/usr/lib/libretro'),
                 Path.home() / '.config/retroarch/cores']
    for root in roots:
        path = Path(root) / (name + '_libretro.so')
        if path.is_file():
            return path
    return None

def retro_command(entry, config, core_roots=None):
    key = entry.system.lower()
    if key not in SYSTEMS:
        raise ValueError('Unsupported system')
    core = find_core(SYSTEMS[key][1], core_roots)
    if core is None:
        raise FileNotFoundError('Core missing for ' + entry.system + '. Open Settings → Diagnostics.')
    return ['retroarch', '--config', str(config), '-L', str(core), str(entry.path)]

def media_command(path):
    return ['mpv', '--fullscreen', '--keep-open=yes', '--input-ipc-server=' +
            str(Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / ('bmo-mpv-' + str(os.getuid()) + '.sock')),
            '--', str(path)] if os.name != 'nt' else ['mpv', '--fullscreen', '--', str(path)]


def dolphin_command(entry, home):
    runtime = Path(home) / '.local/share/bmo-dolphin/root/usr'
    bundled = runtime / 'games/dolphin-emu-nogui'
    if os.access(bundled, os.X_OK):
        command = ['env', f'LD_LIBRARY_PATH={runtime / "lib/aarch64-linux-gnu"}', str(bundled)]
    else:
        executable = shutil.which('dolphin-emu-nogui')
        if not executable:
            raise FileNotFoundError('Dolphin is needed to play Wii games.')
        command = [executable]
    return command + ['--user', str(Path(home) / '.config/bmo/dolphin'),
                      '--platform', 'x11', '--video_backend', 'Vulkan',
                      '--config', 'Dolphin.Display.Fullscreen=True',
                      '--config', 'Dolphin.Interface.SkipNKitWarning=True',
                      '--exec', str(entry.path)]

def write_retro_config(home):
    home = Path(home)
    config = home / '.config/bmo/retroarch.cfg'
    config.parent.mkdir(parents=True, exist_ok=True)
    dirs = {k: home / 'BMO' / v for k, v in {
        'savefile_directory': 'saves', 'savestate_directory': 'states',
        'system_directory': 'bios', 'screenshot_directory': 'screenshots'}.items()}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    settings = {
        'video_driver': 'gl', 'video_fullscreen': 'true',
        'video_windowed_fullscreen': 'true', 'video_smooth': 'false',
        'video_vsync': 'true', 'audio_driver': 'pulse',
        'menu_driver': 'ozone', 'config_save_on_exit': 'true',
        'libretro_info_path':'/usr/share/libretro/info',
          'libretro_directory':str(home/'.config/retroarch/cores'),
          'core_info_cache_enable':'false',
        'assets_directory':'/usr/share/libretro/assets',
        'joypad_autoconfig_dir':str(home/'.config/retroarch/autoconfig'),
        'core_options_path':str(home/'.config/bmo/core-options.cfg'),
        'savestate_auto_save': 'true', 'savestate_auto_load': 'false',
        'input_autodetect_enable': 'true', 'input_exit_emulator': 'escape',
        'input_menu_toggle': 'f1', 'input_menu_toggle_gamepad_combo': '2',
        'menu_mouse_enable': 'true', 'menu_pointer_enable': 'true',
        'input_save_state': 'f2', 'input_load_state': 'f4',
        'all_users_control_menu': 'true', 'pause_nonactive': 'true',
        'stdin_cmd_enable':'true',
        'quit_press_twice':'false',
        'input_overlay':str(home/'BMO/controls/bmo.cfg'),
        'input_overlay_enable':'true','input_overlay_hide_in_menu':'true',
        'input_overlay_pointer_enable':'true',
        'input_overlay_hide_when_gamepad_connected':'false','input_overlay_opacity':'0.70',
        'menu_savestate_resume':'false',
        'sort_savefiles_enable': 'true', 'sort_savestates_enable': 'true',
    }
    settings.update({k: str(v) for k, v in dirs.items()})
    # Keep user controller remaps and audio settings after first install.
    if not config.exists():
        config.write_text(''.join(f'{k} = "{v}"\n' for k, v in settings.items()))
    return config

def installed_native():
    return [(title, shutil.which(exe)) for title, exe in NATIVE if shutil.which(exe)]
