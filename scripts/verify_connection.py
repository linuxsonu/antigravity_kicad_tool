#!/usr/bin/env python3
"""Diagnostic script to verify Python deps, kicad-cli, MCP stdio handshake, and live KiCad IPC."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))


def check_packages() -> tuple[bool, list[str]]:
    required = ["mcp", "kipy", "pydantic", "PIL", "pypdf", "requests", "numpy", "shapely", "scipy"]
    missing: list[str] = []
    for mod in required:
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        print(f"[FAIL] Missing Python packages: {', '.join(missing)}")
        return False, missing
    print(f"[OK]   Python {sys.version.split()[0]} with all required packages ({len(required)}/{len(required)})")
    return True, []


def check_kicad_cli(explicit_path: str | None = None) -> tuple[bool, str | None]:
    from tools.ipc_client import find_kicad_cli

    cli_path = explicit_path or find_kicad_cli()
    try:
        proc = subprocess.run([cli_path, "--version"], capture_output=True, text=True, timeout=15)
        if proc.returncode == 0:
            ver = (proc.stdout or proc.stderr).strip().splitlines()[0]
            print(f"[OK]   kicad-cli: {cli_path} ({ver})")
            return True, cli_path
        print(f"[WARN] kicad-cli exited {proc.returncode}: {cli_path}")
        return False, cli_path
    except OSError as exc:
        print(f"[WARN] kicad-cli not reachable ({cli_path}): {exc}")
        return False, None


def check_stdio_handshake(timeout_s: float = 30.0) -> tuple[bool, int]:
    """Spawn `mcp_server.py` over stdio and run initialize + tools/list JSON-RPC."""
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    existing_py = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{REPO_DIR}{os.pathsep}{existing_py}" if existing_py else str(REPO_DIR)

    proc = subprocess.Popen(
        [sys.executable, str(REPO_DIR / "mcp_server.py")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=str(REPO_DIR),
    )

    def _send(msg: dict) -> None:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()

    def _recv_id(target_id: int) -> dict:
        assert proc.stdout is not None
        while True:
            line = proc.stdout.readline()
            if not line:
                err = proc.stderr.read() if proc.stderr else ""
                raise RuntimeError(f"MCP server closed stdout early. stderr:\n{err[:2000]}")
            stripped = line.strip()
            if not stripped:
                continue
            payload = json.loads(stripped)
            if payload.get("id") == target_id:
                return payload

    try:
        _send({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "verify_connection", "version": "1.0.0"},
            },
        })
        init_resp = _recv_id(1)
        if "error" in init_resp:
            raise RuntimeError(f"initialize failed: {init_resp['error']}")

        _send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        _send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tools_resp = _recv_id(2)
        if "error" in tools_resp:
            raise RuntimeError(f"tools/list failed: {tools_resp['error']}")

        tools = tools_resp.get("result", {}).get("tools", [])
        count = len(tools)
        if count < 50:
            print(f"[FAIL] MCP stdio handshake returned only {count} tools (expected >= 50)")
            return False, count
        print(f"[OK]   MCP stdio JSON-RPC handshake succeeded ({count} tools discovered)")
        return True, count
    except Exception as exc:
        print(f"[FAIL] MCP stdio handshake failed: {exc}")
        return False, 0
    finally:
        if proc.stdin:
            try:
                proc.stdin.close()
            except OSError:
                pass
        try:
            proc.wait(timeout=min(5.0, timeout_s))
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def check_kicad_ipc() -> bool:
    try:
        from kipy import KiCad

        kicad = KiCad()
        kicad.ping()
        print("[OK]   Live KiCad IPC connection verified (ping succeeded)")
        return True
    except Exception as exc:
        print(f"[FAIL] Live KiCad IPC connection failed: {exc}")
        print("       Ensure KiCad 9/10 PCB Editor is open and Preferences -> Plugins -> Enable KiCad API is checked.")
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify kicad-antigravity-mcp installation and connectivity.")
    parser.add_argument("--skip-kicad", action="store_true", help="Skip live KiCad IPC ping check.")
    parser.add_argument("--kicad-cli", default=None, help="Explicit path to kicad-cli executable.")
    args = parser.parse_args(argv)

    ok_pkgs, _ = check_packages()
    check_kicad_cli(args.kicad_cli)
    ok_stdio, _ = check_stdio_handshake()

    if args.skip_kicad:
        print("[INFO] Skipping live KiCad IPC ping (--skip-kicad)")
        ok_ipc = True
    else:
        ok_ipc = check_kicad_ipc()

    return 0 if (ok_pkgs and ok_stdio and ok_ipc) else 1


if __name__ == "__main__":
    raise SystemExit(main())
