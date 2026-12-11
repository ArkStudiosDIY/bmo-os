# Add your own games

1. Run the [BMO installer](SETUP.md) once to create the library folders.
2. Copy game dumps or homebrew you have permission to use to `~/BMO/roms/<system>/`. Put BIOS files you supply in `~/BMO/bios/` when a core requires them. Follow the core's documentation for exact filenames.
3. Open **Games** in BMO, select an entry, and choose **Play**. If the game is listed but cannot start, check that the corresponding RetroArch core is installed.

For RetroArch games, press the blue triangle to open the in-game menu. **Save snapshot** confirms when a file is written. Normal game saves stay under **~/BMO/saves**. Snapshots are separate and live under **~/BMO/states**. **Continue Kirby** is an example voice command that offers the latest manual snapshot for a matching game.

| Folder | System | Example extensions |
| --- | --- | --- |
| `nes` | NES | `.nes` |
| `snes` | SNES | `.sfc`, `.smc` |
| `gb`, `gbc`, `gba` | Game Boy family | `.gb`, `.gbc`, `.gba` |
| `nds` | Nintendo DS | `.nds` |
| `megadrive` | Genesis / Mega Drive | `.md`, `.gen` |
| `psx` | PlayStation | `.cue`, `.chd`, `.m3u` |

The installer tries additional emulator cores where available. Check `~/.config/bmo/optional-packages-missing.txt` if a system is unavailable. The public release starts with an empty library. [RetroArch core documentation](https://docs.libretro.com/library/)
