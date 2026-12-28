<p align="center"><img src="ani.png" width="108" alt="Ani"></p>

# Ani

A keyboard-driven terminal interface for ani-cli with cover previews, season browsing, local watch history, timestamp resume and episode autoplay. Windows x64 preview 0.1.0.

## Start on Windows

1. Install [Git for Windows](https://gitforwindows.org/) with its standard Git Bash tools. Install [mpv](https://mpv.io/installation/) and add the folder containing mpv.exe to PATH. Open a fresh Windows Terminal and check that both `git --version` and `mpv --version` work.
2. Download **Ani-Windows-x64-0.1.0-preview.zip** from Releases. Extract the whole ZIP to a writable folder. The release includes Python and its libraries. The GitHub source ZIP does not.
3. In PowerShell, change into the extracted Ani folder and run `.\ani.cmd`. Use a UTF-8 terminal with true color. For a global command, add that folder to your user PATH and reopen Terminal.

## Controls

| Key | Action |
| --- | --- |
| Tab | Switch between Continue Watching, Trending and Search |
| / | Search by title |
| ↑ ↓ | Browse titles |
| s | Explore linked seasons, movies and specials |
| Enter | Open episodes or play |
| ← → | Change episode |
| d | Toggle sub/dub |
| 0 | Play from the beginning |
| x then y | Remove a show and its saved positions |
| Esc | Go back |
| q | Quit Ani |

Close mpv early to save your position. Reaching the end starts the next available episode in the same season. Quit mpv separately to stop playback.

## Data and limitations

Windows stores history, positions and cover cache in `%LOCALAPPDATA%\Ani`. Linux uses ani-cli's existing history. AniList provides metadata and covers. Searches and title lookups go to external providers. Playback depends on provider availability and media seek support. Use only content you are authorized to access.

This preview was smoke-tested under Wine. Native Windows playback, console rendering and autoplay still need verification. Please include terminal type and version when reporting bugs and remove private paths and viewing details.

## From source

Use Python 3.14 and install the packages in requirements.txt into a virtual environment. Run `python smoke.py` for offline checks and `python ani.py` to start. On Linux install mpv, curl, grep, sed and coreutils. On Windows use the dependencies above.

To reproduce the Windows bundle, unpack the [CPython 3.14.11 x64 embeddable distribution](https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip) into runtime, then run `py -3.14 -m pip install --only-binary=:all: --target runtime -r requirements.txt` on Windows x64. Run `runtime\python.exe -X utf8 smoke.py` and distribute the project files with runtime, excluding Git metadata and caches.

## Credits and license

Code is licensed under GPL v3. Includes unmodified [pystardust/ani-cli 5.2.0](https://github.com/pystardust/ani-cli/tree/90238a891fbf96291b7dccf8f2fb2fa16638ddb0) in vendor/ani-cli. See LICENSE. The adapter loads its shell functions and adds an mpv resume hook at runtime. The release contains Python and third-party libraries under their respective licenses in runtime. The corner artwork is user-supplied. This project is independent of AniList, mpv and ani-cli.
