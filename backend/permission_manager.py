"""Windows administrator privilege detection and UAC elevation helper."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from utils.logger import get_logger

logger = get_logger("permission_manager")


def is_admin() -> bool:
    """Return True if the current process is running with administrator/root privileges."""
    if sys.platform != "win32":
        import os

        try:
            return os.geteuid() == 0
        except AttributeError:
            return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not determine admin status: %s", exc)
        return False


def restart_as_admin(script_path: str | None = None, args: list[str] | None = None) -> bool:
    """Prompt Windows UAC to relaunch the application with administrator privileges.

    Resolves the absolute script path and passes its directory as the working
    directory so elevated Python does not start in C:\\Windows\\System32.
    """
    if sys.platform != "win32":
        logger.info("Windows UAC elevation is not applicable on platform '%s'.", sys.platform)
        return False
    target_path = Path(script_path or sys.argv[0]).resolve()
    working_dir = str(target_path.parent)
    extra_args = args if args is not None else sys.argv[1:]
    params = " ".join(f'"{a}"' if " " in str(a) else str(a) for a in [target_path, *extra_args])

    logger.info("Requesting UAC elevation to relaunch: %s (cwd=%s)", target_path, working_dir)
    try:
        result = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            sys.executable,
            params,
            working_dir,
            1,  # SW_SHOWNORMAL
        )
        # ShellExecuteW returns a value > 32 on success.
        if result > 32:
            return True
        logger.warning("UAC elevation declined or failed (code=%s).", result)
        return False
    except Exception as exc:  # noqa: BLE001
        logger.error("UAC elevation error: %s", exc)
        return False
