"""KiCad 9/10 Schematic Editor IPC action for KiCad Pilot AI Chat.

Scoped exclusively to `"schematic"` so PCB Editor keeps a single docked toolbar icon.

Behavior:
1. Ensures the local KiCad Pilot HTTP server (`server.py` on `127.0.0.1:8765`) is running.
2. When the in-process PCB Editor plugin heartbeat is alive (`GET /dock-bridge/status`),
   sends `POST /dock-bridge/request-schematic` to toggle the native docked `AIChatWebPanel`
   inside Schematic Editor and exits immediately.
3. When Schematic Editor is opened standalone (no in-process PCB Editor plugin heartbeat),
   spawns a detached non-modal, non-topmost WebView window (`--webview-window`) pointing at
   `/ui?theme=<dark|light>&editor=schematic&token=<tok>` that auto-closes once native
   in-process docking becomes active.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

SERVER_URL = os.environ.get("KICAD_PILOT_URL", "http://127.0.0.1:8765")
SERVER_LOG_PATH = os.path.join(os.path.expanduser("~"), ".kicad-pilot", "server.log")
TOKEN_HEADER = "X-KiCad-Pilot-Token"
FALLBACK_TITLE = "AI Chat (Schematic)"
_STRIPPED_ENV_KEYS = ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "__PYVENV_LAUNCHER__")


def _config_path() -> str:
    return os.path.join(os.path.expanduser("~"), ".kicad-pilot", "config.json")


def _resolve_install_dir() -> str:
    env_dir = os.environ.get("KICAD_PILOT_DIR", "").strip()
    if env_dir and os.path.isfile(os.path.join(os.path.expanduser(env_dir), "server.py")):
        return os.path.expanduser(env_dir)

    cfg_path = _config_path()
    if os.path.isfile(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8-sig") as fh:
                cfg = json.load(fh)
            idir = os.path.expanduser(str(cfg.get("install_dir") or ""))
            if idir and os.path.isfile(os.path.join(idir, "server.py")):
                return idir
        except Exception:
            pass

    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (
        os.path.join(here, "backend"),
        os.path.dirname(here),
        os.path.dirname(os.path.dirname(here)),
        os.path.join(os.path.expanduser("~"), "kicad-pilot"),
        os.path.join(os.path.expanduser("~"), ".kicad-pilot"),
    ):
        if os.path.isfile(os.path.join(cand, "server.py")):
            return cand
    return os.path.dirname(here)


def _venv_python_in(venv_dir: str) -> str:
    if sys.platform.startswith("win"):
        return os.path.join(venv_dir, "Scripts", "python.exe")
    return os.path.join(venv_dir, "bin", "python")


def _resolve_venv_python(install_dir: str) -> str:
    cfg_path = _config_path()
    if os.path.isfile(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8-sig") as fh:
                py = os.path.expanduser(str(json.load(fh).get("python") or ""))
            if py and os.path.isfile(py):
                return py
        except Exception:
            pass
    for cand in (
        _venv_python_in(os.path.join(install_dir, ".venv")),
        _venv_python_in(os.path.join(os.path.expanduser("~"), ".kicad-pilot", ".venv")),
    ):
        if os.path.isfile(cand):
            return cand
    return sys.executable


def _read_session_token(install_dir: str) -> str:
    env_tok = os.environ.get("KICAD_PILOT_TOKEN", "").strip()
    if env_tok:
        return env_tok
    candidates = [
        os.path.join(os.path.expanduser("~"), ".kicad-pilot", ".session_token"),
        os.path.join(install_dir, ".session_token"),
    ]
    for p in candidates:
        try:
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8-sig") as fh:
                    tok = fh.read().strip()
                if tok:
                    return tok
        except Exception:
            pass
    return ""


def _build_server_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in _STRIPPED_ENV_KEYS}
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _is_server_up(timeout: float = 0.8) -> bool:
    try:
        with urllib.request.urlopen(f"{SERVER_URL}/health", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def _ensure_server_running(install_dir: str) -> tuple[bool, bool]:
    """Return `(ok, freshly_started)`."""
    if _is_server_up():
        return True, False

    server_script = os.path.join(install_dir, "server.py")
    if not os.path.isfile(server_script):
        return False, False

    venv_py = _resolve_venv_python(install_dir)
    kwargs: dict = {}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
            subprocess, "DETACHED_PROCESS", 0
        )
    else:
        kwargs["start_new_session"] = True

    log_fh = None
    try:
        os.makedirs(os.path.dirname(SERVER_LOG_PATH), exist_ok=True)
        log_fh = open(SERVER_LOG_PATH, "a", encoding="utf-8")
        log_fh.write(f"\n--- KiCad Pilot server start (schematic IPC, {time.strftime('%Y-%m-%d %H:%M:%S')}) ---\n")
        log_fh.flush()
    except Exception:
        log_fh = None

    proc = None
    try:
        proc = subprocess.Popen(
            [venv_py, server_script],
            cwd=install_dir,
            env=_build_server_env(),
            stdin=subprocess.DEVNULL,
            stdout=log_fh if log_fh is not None else subprocess.DEVNULL,
            stderr=subprocess.STDOUT if log_fh is not None else subprocess.DEVNULL,
            **kwargs,
        )
    except Exception:
        return False, False
    finally:
        if log_fh is not None:
            try:
                log_fh.close()
            except Exception:
                pass

    for _ in range(120):
        time.sleep(0.25)
        if _is_server_up():
            return True, True
        if proc is not None and proc.poll() is not None:
            break
    return False, True


def _http_json(
    method: str,
    endpoint: str,
    token: str,
    payload: dict | None = None,
    timeout: float = 1.5,
) -> dict | None:
    try:
        headers: dict[str, str] = {}
        if token:
            headers[TOKEN_HEADER] = token
        data = None
        if method == "POST":
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload if payload is not None else {}).encode("utf-8")
        req = urllib.request.Request(
            f"{SERVER_URL}{endpoint}",
            data=data,
            headers=headers,
            method=method,
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            obj = json.loads(raw) if raw.strip() else {}
            return obj if isinstance(obj, dict) else {}
    except Exception:
        return None


def _get_dock_bridge_status(token: str) -> dict | None:
    return _http_json("GET", "/dock-bridge/status", token, timeout=1.0)


def _request_schematic_dock(token: str, freshly_started: bool) -> bool:
    attempts = 5 if freshly_started else 2
    delay = 0.30 if freshly_started else 0.25
    alive = False
    for idx in range(attempts):
        status = _get_dock_bridge_status(token)
        if isinstance(status, dict) and status.get("in_process_alive"):
            alive = True
            break
        if idx + 1 < attempts:
            time.sleep(delay)

    if not alive:
        return False

    res = _http_json("POST", "/dock-bridge/request-schematic", token, payload={}, timeout=1.5)
    return bool(isinstance(res, dict) and res.get("in_process_alive"))


def _focus_existing_fallback_window() -> bool:
    """Focus existing standalone fallback window on Windows if already open."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, FALLBACK_TITLE)
        if hwnd:
            SW_RESTORE = 9
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetForegroundWindow(hwnd)
            return True
    except Exception:
        pass
    return False


def _iter_python_candidates() -> list[str]:
    candidates: list[str] = []

    def _add(p: str | None) -> None:
        if not p:
            return
        norm = os.path.normcase(os.path.abspath(p))
        if any(os.path.normcase(os.path.abspath(c)) == norm for c in candidates):
            return
        if os.path.isfile(p):
            candidates.append(p)

    # Current interpreter and its base prefix (for venvs spawned by KiCad's IPC runtime).
    _add(sys.executable)
    base_dir = getattr(sys, "base_prefix", "")
    if base_dir:
        if sys.platform.startswith("win"):
            _add(os.path.join(base_dir, "pythonw.exe"))
            _add(os.path.join(base_dir, "python.exe"))
        else:
            _add(os.path.join(base_dir, "bin", "python3"))
            _add(os.path.join(base_dir, "bin", "python"))

    # KiCad user config `api.interpreter_path`.
    appdata_roots: list[str] = []
    if sys.platform.startswith("win"):
        if os.environ.get("APPDATA"):
            appdata_roots.append(os.path.join(os.environ["APPDATA"], "kicad"))
    elif sys.platform == "darwin":
        appdata_roots.append(os.path.join(os.path.expanduser("~"), "Library", "Preferences", "kicad"))
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
        appdata_roots.append(os.path.join(xdg, "kicad"))

    for root in appdata_roots:
        for ver in ("10.0", "9.0"):
            cfg = os.path.join(root, ver, "kicad_common.json")
            if not os.path.isfile(cfg):
                continue
            try:
                with open(cfg, "r", encoding="utf-8-sig") as fh:
                    data = json.load(fh)
                interp = str((data.get("api") or {}).get("interpreter_path") or "").strip()
                if interp:
                    _add(interp)
                    interp_dir = os.path.dirname(interp)
                    if sys.platform.startswith("win"):
                        _add(os.path.join(interp_dir, "pythonw.exe"))
                        _add(os.path.join(interp_dir, "python.exe"))
            except Exception:
                pass

    # Infer KiCad's bundled Python alongside `kicad-cli`.
    for cli_path in (os.environ.get("KICAD_CLI", "").strip(), shutil.which("kicad-cli")):
        if not cli_path:
            continue
        bin_dir = os.path.dirname(os.path.abspath(cli_path))
        if sys.platform.startswith("win"):
            _add(os.path.join(bin_dir, "pythonw.exe"))
            _add(os.path.join(bin_dir, "python.exe"))
        else:
            _add(os.path.join(bin_dir, "python3"))
            _add(os.path.join(bin_dir, "python"))

    return candidates


def _find_wx_webview_python() -> str | None:
    kwargs: dict = {}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    for py in _iter_python_candidates():
        try:
            proc = subprocess.run(
                [py, "-c", "import wx, wx.html2"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                env=_build_server_env(),
                **kwargs,
            )
            if proc.returncode == 0:
                return py
        except Exception:
            continue
    return None


def _build_ui_url(token: str, dark: bool = True) -> str:
    theme = "dark" if dark else "light"
    tok_q = f"&token={urllib.parse.quote(token)}" if token else ""
    return f"{SERVER_URL}/ui?theme={theme}&editor=schematic{tok_q}"


def _find_schematic_window_rect_win() -> tuple[int, int, int, int] | None:
    """Find KiCad Schematic Editor screen rect `(left, top, right, bottom)` on Windows."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        found: list[tuple[int, int, int, int]] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def _enum_cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value or ""
            if "Schematic Editor" in title:
                rect = wintypes.RECT()
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    found.append((rect.left, rect.top, rect.right, rect.bottom))
                    return False
            return True

        user32.EnumWindows(_enum_cb, 0)
        return found[0] if found else None
    except Exception:
        return None


def _run_webview_window() -> int:
    """Run the non-modal, non-topmost fallback Schematic AI Chat WebView window."""
    if _focus_existing_fallback_window():
        return 0

    import wx
    import wx.html2 as wx_html2

    install_dir = _resolve_install_dir()
    token = _read_session_token(install_dir)
    app = wx.App(False)
    checker = wx.SingleInstanceChecker(f"kicad-pilot-schematic-ui-{os.getpid() if False else 'singleton'}")
    if checker.IsAnotherRunning():
        _focus_existing_fallback_window()
        return 0

    dark = True
    try:
        dark = bool(wx.SystemSettings.GetAppearance().IsDark())
    except Exception:
        pass

    width, height = 380, 720
    pos = wx.DefaultPosition
    sch_rect = _find_schematic_window_rect_win()
    if sch_rect is not None:
        left, top, _right, bottom = sch_rect
        win_h = max(480, min(height, bottom - top - 80))
        height = win_h
        pos = (left + 12, top + 64)

    frame = wx.Frame(
        None,
        title=FALLBACK_TITLE,
        pos=pos,
        size=(width, height),
        style=wx.DEFAULT_FRAME_STYLE,
    )

    icon_cand = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")
    if not os.path.isfile(icon_cand):
        icon_cand = os.path.join(install_dir, "pcm", "icon.png")
    if os.path.isfile(icon_cand):
        try:
            img = wx.Image(icon_cand, wx.BITMAP_TYPE_PNG)
            if img.IsOk():
                icon = wx.Icon()
                icon.CopyFromBitmap(wx.Bitmap(img.Scale(32, 32, wx.IMAGE_QUALITY_HIGH)))
                frame.SetIcon(icon)
        except Exception:
            pass

    if sys.platform.startswith("win"):
        edge_backend = getattr(wx_html2, "WebViewBackendEdge", None)
        if edge_backend is not None and wx_html2.WebView.IsBackendAvailable(edge_backend):
            webview = wx_html2.WebView.New(frame, backend=edge_backend)
        else:
            webview = wx_html2.WebView.New(frame)
    else:
        webview = wx_html2.WebView.New(frame)

    sizer = wx.BoxSizer(wx.VERTICAL)
    sizer.Add(webview, 1, wx.EXPAND)
    frame.SetSizer(sizer)
    webview.LoadURL(_build_ui_url(token, dark=dark))

    class _DockTakeoverTimer(wx.Timer):
        def Notify(self) -> None:
            status = _get_dock_bridge_status(token)
            if isinstance(status, dict) and status.get("in_process_alive"):
                try:
                    self.Stop()
                except Exception:
                    pass
                try:
                    frame.Close()
                except Exception:
                    pass

    timer = _DockTakeoverTimer()

    def _on_close(evt) -> None:
        try:
            timer.Stop()
        except Exception:
            pass
        evt.Skip()

    frame.Bind(wx.EVT_CLOSE, _on_close)
    timer.Start(1500)
    frame.Show()
    frame.Raise()
    app.SetTopWindow(frame)
    app.MainLoop()
    del checker
    return 0


def _launch_fallback_ui(token: str) -> None:
    if _focus_existing_fallback_window():
        return
    wx_py = _find_wx_webview_python()
    if wx_py:
        kwargs: dict = {}
        if sys.platform.startswith("win"):
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
                subprocess, "DETACHED_PROCESS", 0
            )
        else:
            kwargs["start_new_session"] = True
        try:
            subprocess.Popen(
                [wx_py, os.path.abspath(__file__), "--webview-window"],
                env=_build_server_env(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                **kwargs,
            )
            return
        except Exception:
            pass
    webbrowser.open(_build_ui_url(token, dark=True))


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--webview-window" in args:
        return _run_webview_window()

    install_dir = _resolve_install_dir()
    ok, freshly_started = _ensure_server_running(install_dir)
    if not ok:
        return 1

    token = _read_session_token(install_dir)
    if _request_schematic_dock(token, freshly_started):
        return 0

    _launch_fallback_ui(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
