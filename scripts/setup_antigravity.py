#!/usr/bin/env python3
"""Cross-platform Google Antigravity setup script for kicad-antigravity-mcp.

Creates a Python virtual environment, installs dependencies, detects `kicad-cli`,
optionally installs the pinned KiCadRoutingTools Rust A* autorouter, merges the
MCP server entry into Antigravity's `mcp_config.json`, and optionally installs
the Antigravity plugin bundle.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = Path.home() / ".gemini" / "antigravity" / "mcp_config.json"
DEFAULT_PLUGIN_DIR = Path.home() / ".gemini" / "config" / "plugins" / "kicad-antigravity-mcp"


def _windows_registry_candidates() -> list[str]:
    """Query Windows Registry App Paths and Uninstall keys for KiCad installs."""
    found: list[str] = []
    try:
        import winreg
    except ImportError:
        return found

    for hive, subkey in (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\kicad-cli.exe"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\kicad-cli.exe"),
    ):
        try:
            with winreg.OpenKey(hive, subkey) as key:
                val, _ = winreg.QueryValueEx(key, "")
                if val:
                    found.append(str(val).strip('"'))
        except OSError:
            continue

    for hive, root in (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ):
        try:
            with winreg.OpenKey(hive, root) as root_key:
                idx = 0
                while True:
                    try:
                        child_name = winreg.EnumKey(root_key, idx)
                    except OSError:
                        break
                    idx += 1
                    try:
                        with winreg.OpenKey(root_key, child_name) as child:
                            display_name, _ = winreg.QueryValueEx(child, "DisplayName")
                            if "kicad" not in str(display_name).lower():
                                continue
                            install_loc, _ = winreg.QueryValueEx(child, "InstallLocation")
                            if install_loc:
                                loc = Path(str(install_loc).strip('"'))
                                found.append(str(loc / "bin" / "kicad-cli.exe"))
                    except OSError:
                        continue
        except OSError:
            continue
    return found


def detect_kicad_cli(explicit_path: str | None = None) -> str | None:
    """Detect `kicad-cli` across Windows, macOS, and Linux."""
    if explicit_path:
        p = Path(explicit_path).expanduser()
        return str(p) if p.exists() else explicit_path

    env_cli = os.environ.get("KICAD_CLI", "").strip()
    if env_cli and Path(env_cli).exists():
        return env_cli

    which_cli = shutil.which("kicad-cli")
    if which_cli:
        return which_cli

    candidates: list[str] = []
    if sys.platform == "darwin":
        candidates.extend([
            "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
            "/Applications/KiCad 10/KiCad.app/Contents/MacOS/kicad-cli",
            "/Applications/KiCad 9/KiCad.app/Contents/MacOS/kicad-cli",
        ])
    elif sys.platform.startswith("win"):
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf_x86 = os.environ.get("ProgramFiles(x86)", "")
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        for root in (pf, pf_x86):
            if not root:
                continue
            for ver in ("10.0", "9.0", ""):
                base = Path(root) / "KiCad" / ver if ver else Path(root) / "KiCad"
                candidates.append(str(base / "bin" / "kicad-cli.exe"))
        if local_app_data:
            for ver in ("10.0", "9.0", ""):
                base = Path(local_app_data) / "Programs" / "KiCad" / ver if ver else Path(local_app_data) / "Programs" / "KiCad"
                candidates.append(str(base / "bin" / "kicad-cli.exe"))
        candidates.extend(_windows_registry_candidates())
        for drive in ("C:", "D:", "E:"):
            for ver in ("10.0", "9.0", ""):
                base = Path(f"{drive}\\") / "KiCad" / ver if ver else Path(f"{drive}\\") / "KiCad"
                candidates.append(str(base / "bin" / "kicad-cli.exe"))
    else:
        candidates.extend([
            "/usr/bin/kicad-cli",
            "/usr/local/bin/kicad-cli",
            "/snap/bin/kicad-cli",
        ])

    seen: set[str] = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if Path(candidate).exists():
            return candidate
    return None


def venv_python_path(repo_dir: Path, platform_name: str | None = None) -> Path:
    """Return the expected virtualenv Python interpreter path."""
    plat = platform_name or sys.platform
    if plat.startswith("win"):
        return repo_dir / ".venv" / "Scripts" / "python.exe"
    return repo_dir / ".venv" / "bin" / "python"


def build_server_entry(
    venv_python: Path,
    mcp_server_path: Path,
    kicad_cli: str | None,
    platform_name: str | None = None,
) -> dict[str, Any]:
    """Build an Antigravity `mcpServers` entry for stdio transport."""
    plat = platform_name or sys.platform
    env: dict[str, str] = {}
    if kicad_cli:
        env["KICAD_CLI"] = kicad_cli
    if plat.startswith("win"):
        env["PYTHONUTF8"] = "1"

    entry: dict[str, Any] = {
        "command": str(venv_python),
        "args": [str(mcp_server_path)],
    }
    if env:
        entry["env"] = env
    return entry


def merge_mcp_config(
    config_path: Path,
    server_name: str,
    entry: dict[str, Any],
    dry_run: bool = False,
) -> dict[str, Any]:
    """Merge `server_name` into `mcp_config.json`, preserving existing servers.

    Creates a `.bak` backup before overwriting an existing file.
    """
    existing_text = ""
    data: dict[str, Any] = {}
    if config_path.exists():
        existing_text = config_path.read_text(encoding="utf-8")
        if existing_text.strip():
            loaded = json.loads(existing_text)
            if not isinstance(loaded, dict):
                raise ValueError(f"{config_path} must contain a JSON object at top level.")
            data = loaded

    mcp_servers = data.get("mcpServers")
    if not isinstance(mcp_servers, dict):
        mcp_servers = {}
    updated = dict(data)
    updated_servers = dict(mcp_servers)
    updated_servers[server_name] = entry
    updated["mcpServers"] = updated_servers

    new_text = json.dumps(updated, indent=2) + "\n"

    if dry_run:
        diff = difflib.unified_diff(
            existing_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            fromfile=f"{config_path} (before)",
            tofile=f"{config_path} (after)",
        )
        diff_str = "".join(diff)
        print(diff_str if diff_str else f"(no changes to {config_path})")
        return updated

    config_path.parent.mkdir(parents=True, exist_ok=True)
    if config_path.exists():
        backup_path = config_path.with_suffix(config_path.suffix + ".bak")
        shutil.copy2(config_path, backup_path)
    config_path.write_text(new_text, encoding="utf-8")
    return updated


def render_plugin_bundle(
    repo_dir: Path,
    target_plugin_dir: Path,
    server_name: str,
    entry: dict[str, Any],
    dry_run: bool = False,
) -> Path:
    """Install the Antigravity plugin bundle with resolved MCP server paths."""
    src_plugin = repo_dir / "antigravity-plugin"
    if not src_plugin.is_dir():
        raise FileNotFoundError(f"Plugin template directory not found: {src_plugin}")

    template_path = src_plugin / "mcp_config.json.template"
    template_text = template_path.read_text(encoding="utf-8")

    env = entry.get("env", {})
    replacements = {
        "__SERVER_NAME__": json.dumps(server_name)[1:-1],
        "__VENV_PYTHON__": json.dumps(str(entry["command"]))[1:-1],
        "__MCP_SERVER_PY__": json.dumps(str(entry["args"][0]))[1:-1],
        "__KICAD_CLI__": json.dumps(str(env.get("KICAD_CLI", "kicad-cli")))[1:-1],
    }
    rendered = template_text
    for token, value in replacements.items():
        rendered = rendered.replace(token, value)

    # Validate rendered JSON and ensure env matches exact platform settings.
    rendered_obj = json.loads(rendered)
    rendered_obj["mcpServers"] = {server_name: entry}
    rendered_final = json.dumps(rendered_obj, indent=2) + "\n"

    if dry_run:
        print(f"[dry-run] Would install Antigravity plugin bundle to: {target_plugin_dir}")
        print(rendered_final)
        return target_plugin_dir

    target_plugin_dir.mkdir(parents=True, exist_ok=True)
    for src_item in src_plugin.rglob("*"):
        if src_item.is_dir() or src_item.name == "mcp_config.json.template":
            continue
        rel = src_item.relative_to(src_plugin)
        dest_item = target_plugin_dir / rel
        dest_item.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_item, dest_item)

    (target_plugin_dir / "mcp_config.json").write_text(rendered_final, encoding="utf-8")
    return target_plugin_dir


def ensure_venv_and_deps(repo_dir: Path, dry_run: bool = False) -> Path:
    """Create `.venv` if missing and install `requirements.txt`."""
    venv_dir = repo_dir / ".venv"
    venv_py = venv_python_path(repo_dir)
    if dry_run:
        print(f"[dry-run] Would ensure virtualenv at {venv_dir} and install requirements.txt")
        return venv_py

    if not venv_dir.exists():
        print(f"==> Creating Python virtual environment at {venv_dir} ...")
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)

    print("==> Upgrading pip and installing requirements.txt ...")
    subprocess.run([str(venv_py), "-m", "pip", "install", "--upgrade", "pip"], check=True)
    subprocess.run([str(venv_py), "-m", "pip", "install", "-r", str(repo_dir / "requirements.txt")], check=True)
    return venv_py


def _read_router_lock(lock_path: Path) -> dict[str, str]:
    lock: dict[str, str] = {}
    for line in lock_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(KRT_[A-Z_]+)=(.*)$", line)
        if m:
            lock[m.group(1)] = m.group(2).strip()
    return lock


def install_router(repo_dir: Path, venv_py: Path, dry_run: bool = False) -> None:
    """Optionally install the pinned KiCadRoutingTools Rust A* autorouter."""
    lock = _read_router_lock(repo_dir / "router.lock")
    krt_repo = os.environ.get("KRT_REPO") or lock.get("KRT_REPO", "")
    krt_commit = os.environ.get("KRT_COMMIT") or lock.get("KRT_COMMIT", "")
    krt_tag = os.environ.get("KRT_TAG") or lock.get("KRT_TAG", "")
    if not re.fullmatch(r"[0-9a-f]{40}", krt_commit):
        raise ValueError(f"router.lock must pin KRT_COMMIT to a 40-char SHA (got {krt_commit!r}).")

    krt_dir = repo_dir / "vendor" / "KiCadRoutingTools"
    if dry_run:
        print(f"[dry-run] Would fetch {krt_repo} @ {krt_commit[:12]} into {krt_dir}")
        return

    krt_dir.parent.mkdir(parents=True, exist_ok=True)
    if not (krt_dir / ".git").exists():
        if krt_dir.exists():
            raise RuntimeError(f"{krt_dir} exists but is not a git checkout; remove it and retry.")
        subprocess.run(["git", "init", "-q", str(krt_dir)], check=True)

    head_proc = subprocess.run(
        ["git", "-C", str(krt_dir), "rev-parse", "-q", "--verify", "HEAD"],
        capture_output=True,
        text=True,
    )
    if head_proc.stdout.strip() != krt_commit:
        dirty_proc = subprocess.run(
            ["git", "-C", str(krt_dir), "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
        )
        if dirty_proc.stdout.strip():
            raise RuntimeError(f"{krt_dir} has local modifications; refusing to reset.")
        print(f"==> Fetching KiCadRoutingTools @ {krt_commit[:12]} ...")
        subprocess.run(["git", "-C", str(krt_dir), "fetch", "-q", "--depth", "1", krt_repo, krt_commit], check=True)
        subprocess.run(
            ["git", "-C", str(krt_dir), "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", "FETCH_HEAD"],
            check=True,
        )

    krt_req = krt_dir / "requirements.txt"
    if krt_req.exists():
        filtered = [
            line for line in krt_req.read_text(encoding="utf-8").splitlines()
            if not line.strip().startswith("ortools")
        ]
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
            tmp.write("\n".join(filtered) + "\n")
            tmp_path = Path(tmp.name)
        try:
            subprocess.run([str(venv_py), "-m", "pip", "install", "-r", str(tmp_path)], check=True)
        finally:
            tmp_path.unlink(missing_ok=True)

    build_args = [str(venv_py), str(krt_dir / "build_router.py")]
    if krt_tag:
        build_args.extend(["--tag", krt_tag])
    print("==> Building/downloading KiCadRoutingTools Rust router module ...")
    res = subprocess.run(build_args, cwd=str(krt_dir))
    if res.returncode != 0:
        print("WARN: Router module install failed; install Rust (https://rustup.rs) and retry --with-router.")


def verify_import(repo_dir: Path, venv_py: Path) -> None:
    """Verify `mcp_server.py` imports cleanly inside the target virtualenv."""
    cmd = [
        str(venv_py),
        "-c",
        (
            f"import sys; sys.path.insert(0, {str(repo_dir)!r}); "
            "import mcp_server; "
            "print(f'==> Verified MCP server: {len(mcp_server.ACTIVE_MCP_TOOLS)} tools loaded')"
        ),
    ]
    subprocess.run(cmd, check=True)


def install_kicad_docked_plugin(
    repo_dir: Path,
    venv_python: Path,
    home_dir: Path | None = None,
    docs_dir: Path | None = None,
    platform_name: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Install the docked KiCad 'AI Chat' plugin and write `~/.kicad-pilot/config.json`."""
    home = home_dir or Path.home()
    plat = platform_name or sys.platform
    cfg_dir = home / ".kicad-pilot"
    cfg_path = cfg_dir / "config.json"
    cfg_payload = {"install_dir": str(repo_dir), "python": str(venv_python)}

    plugin_src = repo_dir / "plugin" / "kicad_ai_chat_plugin.py"
    if not plugin_src.is_file():
        raise FileNotFoundError(f"Docked KiCad plugin not found: {plugin_src}")
    sch_ipc_dir = repo_dir / "plugin" / "schematic_ipc"
    icon_src = repo_dir / "pcm" / "icon.png"

    if plat.startswith("win"):
        docs_root = docs_dir or (home / "Documents")
        candidates = [
            docs_root / "KiCad" / "10.0" / "scripting" / "plugins",
            docs_root / "KiCad" / "9.0" / "scripting" / "plugins",
        ]
    elif plat == "darwin":
        docs_root = docs_dir or (home / "Documents")
        candidates = [
            docs_root / "KiCad" / "10.0" / "scripting" / "plugins",
            docs_root / "KiCad" / "9.0" / "scripting" / "plugins",
        ]
    else:
        candidates = [
            home / ".local" / "share" / "kicad" / "10.0" / "scripting" / "plugins",
            home / ".local" / "share" / "kicad" / "9.0" / "scripting" / "plugins",
        ]

    installed_paths: list[Path] = []
    installed_schematic_paths: list[Path] = []
    if dry_run:
        print(f"[dry-run] Would write {cfg_path}: {json.dumps(cfg_payload)}")
        for dest_dir in candidates:
            if dest_dir.parent.parent.is_dir():
                print(f"[dry-run] Would copy {plugin_src} -> {dest_dir / 'kicad_ai_chat_plugin.py'}")
                installed_paths.append(dest_dir / "kicad_ai_chat_plugin.py")
                if sch_ipc_dir.is_dir():
                    sch_dest_dir = dest_dir.parent.parent / "plugins" / "kicad_pilot_schematic"
                    print(f"[dry-run] Would install Schematic 'AI Chat' IPC plugin -> {sch_dest_dir}")
                    installed_schematic_paths.append(sch_dest_dir / "plugin.json")
        return {"config_path": cfg_path, "installed_paths": installed_paths, "installed_schematic_paths": installed_schematic_paths}

    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(cfg_payload, indent=2) + "\n", encoding="utf-8")
    print(f"==> Wrote KiCad plugin config: {cfg_path}")

    for dest_dir in candidates:
        parent_ver_dir = dest_dir.parent.parent
        if parent_ver_dir.is_dir():
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_file = dest_dir / "kicad_ai_chat_plugin.py"
            shutil.copy2(plugin_src, dest_file)
            print(f"==> Installed docked 'AI Chat' plugin -> {dest_file}")
            installed_paths.append(dest_file)
            if sch_ipc_dir.is_dir():
                sch_dest_dir = parent_ver_dir / "plugins" / "kicad_pilot_schematic"
                sch_dest_dir.mkdir(parents=True, exist_ok=True)
                for fname in ("plugin.json", "requirements.txt", "kicad_pilot_schematic_action.py"):
                    shutil.copy2(sch_ipc_dir / fname, sch_dest_dir / fname)
                sch_icon_src = sch_ipc_dir / "icon.png"
                if sch_icon_src.is_file():
                    shutil.copy2(sch_icon_src, sch_dest_dir / "icon.png")
                elif icon_src.is_file():
                    shutil.copy2(icon_src, sch_dest_dir / "icon.png")
                print(f"==> Installed Schematic 'AI Chat' IPC plugin -> {sch_dest_dir}")
                installed_schematic_paths.append(sch_dest_dir / "plugin.json")

    if not installed_paths:
        print("NOTE: Could not find an existing KiCad 9.0/10.0 user folder.")
        print(f"      Copy {plugin_src} manually into your KiCad scripting/plugins/ folder.")

    if plat.startswith("linux"):
        try:
            __import__("wx.html2")
        except Exception:
            print("WARN: System Python is missing 'wx.html2' (required for the docked AI Chat WebView panel).")
            print("      On Debian/Ubuntu: sudo apt install python3-wxgtk-webview4.0")

    return {"config_path": cfg_path, "installed_paths": installed_paths, "installed_schematic_paths": installed_schematic_paths}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Set up kicad-antigravity-mcp for Google Antigravity and KiCad.")
    parser.add_argument("--with-router", action="store_true", help="Also install pinned KiCadRoutingTools Rust A* autorouter.")
    parser.add_argument("--mcp-only", action="store_true", help="Skip installing the docked KiCad 'AI Chat' plugin.")
    parser.add_argument("--skip-venv", action="store_true", help="Skip creating .venv and installing pip dependencies.")
    parser.add_argument("--skip-config", action="store_true", help="Do not modify Antigravity mcp_config.json.")
    parser.add_argument("--config-path", type=Path, default=DEFAULT_CONFIG_PATH, help="Path to Antigravity mcp_config.json.")
    parser.add_argument("--install-plugin", action="store_true", help="Install the Antigravity plugin bundle to ~/.gemini/config/plugins/kicad-antigravity-mcp/.")
    parser.add_argument("--plugin-dir", type=Path, default=DEFAULT_PLUGIN_DIR, help="Target directory when --install-plugin is passed.")
    parser.add_argument("--server-name", default="kicad-pilot", help="Key name under mcpServers in mcp_config.json.")
    parser.add_argument("--kicad-cli", default=None, help="Explicit path to kicad-cli executable.")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without writing files.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < (3, 10):
        print(f"ERROR: Python 3.10+ is required (found {sys.version.split()[0]}).", file=sys.stderr)
        return 1

    args = parse_args(argv)
    if args.skip_venv:
        candidate = venv_python_path(REPO_DIR)
        venv_py = candidate if candidate.exists() else Path(sys.executable)
    else:
        venv_py = ensure_venv_and_deps(REPO_DIR, dry_run=args.dry_run)

    if args.with_router:
        install_router(REPO_DIR, venv_py, dry_run=args.dry_run)

    kicad_cli = detect_kicad_cli(args.kicad_cli)
    if kicad_cli:
        print(f"==> Detected kicad-cli: {kicad_cli}")
    else:
        print("WARN: kicad-cli not found automatically. Pass --kicad-cli <path> or set KICAD_CLI later.")

    mcp_server_path = REPO_DIR / "mcp_server.py"
    entry = build_server_entry(venv_py, mcp_server_path, kicad_cli)

    if not args.dry_run and not args.skip_venv:
        verify_import(REPO_DIR, venv_py)

    if not args.skip_config:
        merge_mcp_config(args.config_path, args.server_name, entry, dry_run=args.dry_run)
        if not args.dry_run:
            print(f"==> Updated Antigravity MCP config: {args.config_path}")

    if args.install_plugin:
        render_plugin_bundle(REPO_DIR, args.plugin_dir, args.server_name, entry, dry_run=args.dry_run)
        if not args.dry_run:
            print(f"==> Installed Antigravity plugin bundle: {args.plugin_dir}")

    if not args.mcp_only:
        install_kicad_docked_plugin(REPO_DIR, venv_py, dry_run=args.dry_run)

    print("\nNext steps:")
    print("  1. Open KiCad 9/10 and enable: Preferences -> Plugins -> [x] Enable KiCad API")
    print("  2. Open a board (.kicad_pcb) in KiCad PCB Editor.")
    if not args.mcp_only:
        print("  3. (Docked UI) Launch 'AI Chat' from Tools -> External Plugins -> AI Chat.")
        print("  4. Restart/reload MCP servers in Antigravity (Plugins -> Installed -> MCP Servers, or /mcp in CLI).")
        print(f"  5. Verify anytime with: \"{venv_py}\" scripts/verify_connection.py")
    else:
        print("  3. Restart/reload MCP servers in Antigravity (Plugins -> Installed -> MCP Servers, or /mcp in CLI).")
        print(f"  4. Verify anytime with: \"{venv_py}\" scripts/verify_connection.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
