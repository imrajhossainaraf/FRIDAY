"""
System tools — time and (minimal) host environment info.
"""

import datetime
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
