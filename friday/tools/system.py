"""
System tools — time and (minimal) host environment info.
"""

import datetime
import os
import platform

from friday.config import config


def register(mcp):

    @mcp.tool()
    def get_current_time() -> str:
        """Return the current date and time in ISO 8601 format."""
        return datetime.datetime.now().isoformat()

    @mcp.tool()
    def get_system_info() -> dict:
        """
        Return basic information about the host system.

        By default only the OS family is exposed. Set DEBUG=true to include
        detailed version/architecture (avoid sending host fingerprints to a
        cloud LLM in normal use).
        """
        info = {"os": platform.system()}
        if config.DEBUG:
            info.update(
                {
                    "os_version": platform.version(),
                    "machine": platform.machine(),
                    "python_version": platform.python_version(),
                }
            )
        return info

    @mcp.tool()
    def get_system_status() -> str:
        """Report live host status: CPU, memory, disk, and battery."""
        try:
            import psutil
        except ImportError:
            return "System status needs psutil installed, master."
        cpu = psutil.cpu_percent(interval=0.3)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage(os.path.abspath(os.sep))
        parts = [
            f"CPU {cpu:.0f}%",
            f"Memory {mem.percent:.0f}% ({mem.used // (1024**3)}/{mem.total // (1024**3)} GB)",
            f"Disk {disk.percent:.0f}% used",
        ]
        try:
            bat = psutil.sensors_battery()
            if bat is not None:
                state = "charging" if bat.power_plugged else "on battery"
                parts.append(f"Battery {bat.percent:.0f}% ({state})")
        except Exception:
            pass
        return "System status — " + ", ".join(parts) + "."

    @mcp.tool()
    def list_capabilities() -> str:
        """List what FRIDAY can do (use when the master asks 'what can you do?')."""
        return (
            "I can: brief you on world and finance news, search the web and Wikipedia, "
            "give live weather, stock/crypto prices and market charts, convert units and currency, "
            "do math, keep notes and reminders, remember things about you, open apps, files and links, "
            "play music, control volume and the clipboard, report system status, and show any of it "
            "on your screen, master."
        )
