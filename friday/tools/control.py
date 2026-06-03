"""
System & application control — curated, scoped actions (no arbitrary shell).

Lets FRIDAY actually act on the host: open apps/URLs/files, search for files,
list processes, read/write the clipboard, and control volume. Subprocess calls
use argument lists with shell=False; untrusted text goes via stdin, never
string-interpolated into a command. On non-Windows hosts, Windows-only tools
degrade with a clear message.
"""

import os
import platform
import re
import shutil
import subprocess
import webbrowser
from pathlib import Path

_IS_WINDOWS = platform.system() == "Windows"

# Always-available Windows built-ins (not always on PATH as bare names).
_WINDOWS_BUILTINS = {"calc", "mspaint", "explorer", "taskmgr", "notepad", "wt", "control"}


def _app_exists(target: str) -> bool:
    """Best-effort check that an app target is actually launchable on this host."""
    if os.path.isabs(target) and Path(target).exists():
        return True
    if shutil.which(target):  # covers PATH + Windows App Execution Aliases
        return True
    if _IS_WINDOWS:
        if target.lower() in _WINDOWS_BUILTINS or f"{target.lower()}.exe" in {b + ".exe" for b in _WINDOWS_BUILTINS}:
            return True
        # App Paths registry (where Chrome, Spotify-desktop, etc. register).
        try:
            import winreg

            name = target if target.lower().endswith(".exe") else f"{target}.exe"
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(
                        hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name}"
                    ):
                        return True
                except OSError:
                    continue
        except Exception:
            pass
    return False

# Allow letters, digits, spaces and common path chars; block shell metachars
# like & | ; > < ` $ so a launch request can't smuggle a command.
_APP_NAME_RE = re.compile(r"^[A-Za-z0-9 ._\-\\:/()]+$")

_APP_ALIASES = {
    "calculator": "calc",
    "paint": "mspaint",
    "files": "explorer",
    "file explorer": "explorer",
    "task manager": "taskmgr",
    "terminal": "wt",
    "browser": "chrome",
    "vs code": "code",
    "vscode": "code",
}


def register(mcp):

    @mcp.tool()
    def open_application(name: str) -> str:
        """
        Launch an application by name (e.g. 'notepad', 'chrome', 'spotify',
        'calculator'). Returns a confirmation or an error.
        """
        name = name.strip()
        if not name or not _APP_NAME_RE.match(name):
            return "That application name has invalid characters, master. I won't run it."
        target = _APP_ALIASES.get(name.lower(), name)
        if not _app_exists(target):
            return f"I couldn't find {name} on this machine, master."
        try:
            if _IS_WINDOWS:
                # 'start' resolves App Paths + PATH; target stays a single arg.
                subprocess.Popen(["cmd", "/c", "start", "", target], shell=False)
            else:
                subprocess.Popen([target], shell=False)
            return f"Launching {name} now, master."
        except Exception as e:
            return f"I couldn't launch {name}: {e}"

    @mcp.tool()
    def open_url(url: str) -> str:
        """Open a web URL in the default browser."""
        if not re.match(r"^https?://", url.strip()):
            return "I can only open http or https links, master."
        try:
            webbrowser.open(url.strip())
            return f"Opening {url}, master."
        except Exception as e:
            return f"I couldn't open that link: {e}"

    @mcp.tool()
    async def play_music(query: str) -> str:
        """
        Play a song or video by name. Finds the top YouTube result and opens it
        in the browser (auto-plays). e.g. 'play Talking to the Moon'.
        """
        q = query.strip()
        if not q:
            return "What should I play, master?"
        try:
            import httpx

            async with httpx.AsyncClient(
                timeout=10, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}
            ) as client:
                r = await client.get("https://www.youtube.com/results", params={"search_query": q})
                r.raise_for_status()
            match = re.search(r'"videoId":"([\w-]{11})"', r.text)
            if not match:
                return f"I couldn't find anything for '{query}', master."
            webbrowser.open(f"https://www.youtube.com/watch?v={match.group(1)}")
            return f"Playing {query} now, master."
        except Exception as e:
            return f"I couldn't play that, master: {e}"

    @mcp.tool()
    def open_path(path: str) -> str:
        """Open a local file or folder with its default application."""
        p = Path(path).expanduser()
        if not p.exists():
            return f"I can't find {path}, master."
        try:
            if _IS_WINDOWS:
                os.startfile(str(p))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", str(p)], shell=False)
            return f"Opening {p.name}, master."
        except Exception as e:
            return f"I couldn't open that: {e}"

    @mcp.tool()
    def search_files(query: str, directory: str = "") -> str:
        """
        Find files whose name contains 'query' under 'directory'
        (defaults to your home folder). Returns up to 50 matches.
        """
        root = Path(directory).expanduser() if directory else Path.home()
        if not root.exists():
            return f"I can't find the folder {root}, master."
        q = query.lower()
        matches = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]  # skip hidden dirs
            for fn in filenames:
                if q in fn.lower():
                    matches.append(str(Path(dirpath) / fn))
                    if len(matches) >= 50:
                        return "Found (showing first 50):\n" + "\n".join(matches)
        if not matches:
            return f"No files matching '{query}' under {root}, master."
        return f"Found {len(matches)}:\n" + "\n".join(matches)

    @mcp.tool()
    def list_processes(limit: int = 20) -> str:
        """List the top running processes by memory usage."""
        try:
            import psutil
        except ImportError:
            return "Process listing needs psutil installed, master."
        procs = []
        for p in psutil.process_iter(["name", "memory_info"]):
            try:
                mem = p.info["memory_info"].rss if p.info["memory_info"] else 0
                procs.append((p.info["name"] or "?", mem))
            except Exception:
                continue
        procs.sort(key=lambda x: x[1], reverse=True)
        limit = max(1, min(int(limit), 100))
        lines = [f"{name} — {mem // (1024 * 1024)} MB" for name, mem in procs[:limit]]
        return "Top processes by memory:\n" + "\n".join(lines)

    @mcp.tool()
    def get_clipboard() -> str:
        """Return the current text contents of the clipboard."""
        if not _IS_WINDOWS:
            return "Clipboard access is Windows-only here, master."
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
                capture_output=True, text=True, timeout=5,
            )
            return out.stdout.strip() or "(clipboard is empty)"
        except Exception as e:
            return f"I couldn't read the clipboard: {e}"

    @mcp.tool()
    def set_clipboard(text: str) -> str:
        """Copy the given text to the clipboard."""
        if not _IS_WINDOWS:
            return "Clipboard access is Windows-only here, master."
        try:
            # Text via stdin (not interpolated) so it can't become a command.
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", "$input | Set-Clipboard"],
                input=text, text=True, timeout=5,
            )
            return "Copied to clipboard, master."
        except Exception as e:
            return f"I couldn't set the clipboard: {e}"

    @mcp.tool()
    def set_volume(level: int) -> str:
        """Set the master output volume to an absolute level (0–100)."""
        if not _IS_WINDOWS:
            return "Volume control is Windows-only here, master."
        level = max(0, min(100, int(level)))
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            volume.SetMasterVolumeLevelScalar(level / 100.0, None)
            return f"Volume set to {level} percent, master."
        except Exception as e:
            return f"I couldn't set the volume: {e}"

    @mcp.tool()
    def adjust_volume(direction: str) -> str:
        """Nudge volume 'up' or 'down', or 'mute' to toggle mute."""
        if not _IS_WINDOWS:
            return "Volume control is Windows-only here, master."
        keymap = {"up": 175, "down": 174, "mute": 173}
        key = keymap.get(direction.strip().lower())
        if key is None:
            return "Say up, down, or mute, master."
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"(New-Object -ComObject WScript.Shell).SendKeys([char]{key})"],
                timeout=5,
            )
            return f"Volume {direction}, master."
        except Exception as e:
            return f"I couldn't adjust the volume: {e}"
