from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path

def _is_wsl() -> bool:
    try:
        if "WSL_DISTRO_NAME" in os.environ:
            return True
        rel = platform.release().lower()
        return "microsoft" in rel or "wsl" in rel
    except Exception:
        return False

def open_file(path: str | Path) -> bool:
    """Try to open a file with the default OS viewer. Returns True if a command was attempted."""
    p = str(path)
    system = platform.system().lower()

    try:
        # Windows (native)
        if system == "windows":
            os.startfile(p)  # type: ignore[attr-defined]
            return True

        # WSL: use explorer.exe if possible
        if _is_wsl():
            # explorer.exe expects Windows-style path; use wslpath if available
            try:
                win_path = subprocess.check_output(["wslpath", "-w", p], text=True).strip()
                subprocess.Popen(["explorer.exe", win_path])
            except Exception:
                # fallback
                subprocess.Popen(["cmd.exe", "/c", "start", "", p])
            return True

        # macOS
        if system == "darwin":
            subprocess.Popen(["open", p])
            return True

        # Linux
        subprocess.Popen(["xdg-open", p])
        return True
    except Exception:
        return False
