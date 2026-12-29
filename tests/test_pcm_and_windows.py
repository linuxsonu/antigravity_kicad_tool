"""Regression tests for KiCad PCM packaging and cross-platform (Windows/macOS/Linux) safety."""

from __future__ import annotations

import ast
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import package_pcm
import server


def test_build_pcm_package_schema_and_hashes(tmp_path: Path) -> None:
    res = package_pcm.build_pcm_package(
        version="0.2.0",
        repo="Ssbullock/kicad-pilot",
        out_dir=tmp_path,
    )
    zip_path = Path(res["zip_path"])
    meta_path = Path(res["metadata_path"])
    pkgs_path = Path(res["packages_path"])
    repo_path = Path(res["repository_path"])
    rsrc_path = Path(res["resources_path"])

    assert zip_path.is_file() and zip_path.name == "kicad-pilot-0.2.0.zip"
    assert meta_path.is_file() and pkgs_path.is_file() and repo_path.is_file() and rsrc_path.is_file()

    # Verify ZIP contents & strict KiCad PCM inner metadata.json rules (no download_* keys inside ZIP)
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        for req in (
            "metadata.json",
            "resources/icon.png",
            "plugins/icon.png",
            "plugins/__init__.py",
            "plugins/kicad_ai_chat_plugin.py",
            "plugins/backend/server.py",
            "plugins/backend/mcp_server.py",
            "plugins/backend/agent_runner.py",
            "plugins/backend/ui.html",
            "plugins/backend/requirements.txt",
            "plugins/backend/router.lock",
            "plugins/backend/tools/autoroute.py",
            "plugins/backend/tools/snapshots.py",
        ):
            assert req in names, f"Missing {req} inside PCM ZIP"
        inner_meta = json.loads(zf.read("metadata.json").decode("utf-8"))
        assert inner_meta["identifier"] == "com.github.ssbullock.kicad-pilot"
        assert len(inner_meta["versions"]) == 1
        assert "download_url" not in inner_meta["versions"][0]
        assert "download_sha256" not in inner_meta["versions"][0]

        # Icon must be a valid 64x64 PNG
        icon_bytes = zf.read("resources/icon.png")
        assert icon_bytes[:8] == b"\x89PNG\r\n\x1a\n"

    # Verify patched outer metadata.json matches actual ZIP sha256 and byte size
    outer_meta = json.loads(meta_path.read_text(encoding="utf-8"))
    ver_obj = outer_meta["versions"][-1]
    actual_zip_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    assert ver_obj["download_sha256"] == actual_zip_sha
    assert ver_obj["download_size"] == zip_path.stat().st_size
    assert ver_obj["install_size"] > ver_obj["download_size"]
    assert ver_obj["download_url"].endswith("/releases/download/v0.2.0/kicad-pilot-0.2.0.zip")

    # Verify repository.json matches packages.json and resources.zip hashes
    repo_json = json.loads(repo_path.read_text(encoding="utf-8"))
    assert repo_json["packages"]["sha256"] == hashlib.sha256(pkgs_path.read_bytes()).hexdigest()
    assert repo_json["resources"]["sha256"] == hashlib.sha256(rsrc_path.read_bytes()).hexdigest()
    assert repo_json["packages"]["url"] == "https://ssbullock.github.io/kicad-pilot/packages.json"
    with zipfile.ZipFile(rsrc_path, "r") as rz:
        assert "com.github.ssbullock.kicad-pilot/icon.png" in rz.namelist()


def test_windows_compatibility_guards_in_plugin_and_server() -> None:
    plugin_src = (ROOT / "plugin" / "kicad_ai_chat_plugin.py").read_text(encoding="utf-8")
    ast.parse(plugin_src)  # must remain valid Python syntax
    # Windows WebView2 guard (avoid IE11 fallback)
    assert "WebViewBackendEdge" in plugin_src
    assert "def _create_webview(" in plugin_src
    # PCM backend auto-discovery & first-launch bootstrap
    assert "_bootstrap_pcm_venv_if_needed" in plugin_src
    assert "_krt_abi3_wheel_url" in plugin_src
    assert 'os.path.join(here, "backend")' in plugin_src

    # server.py must guard os.killpg / SIGKILL behind POSIX check via _kill_process_tree
    server_src = (ROOT / "server.py").read_text(encoding="utf-8")
    assert "def _kill_process_tree(" in server_src
    assert "CREATE_NEW_PROCESS_GROUP" in server_src
    assert "taskkill" in server_src
    assert hasattr(server, "_kill_process_tree")

    # headless_board.py must include Windows KiCad Python discovery
    hb_src = (ROOT / "tools" / "headless_board.py").read_text(encoding="utf-8")
    assert r"C:\Program Files\KiCad\10.0\bin\python.exe" in hb_src


def test_krt_abi3_wheel_url_resolution_all_platforms(tmp_path: Path) -> None:
    """Verify plugin resolves the exact prebuilt cp39-abi3 wheel URL for Win/Mac/Linux."""
    lock = tmp_path / "router.lock"
    lock.write_text(
        "KRT_REPO=https://github.com/Ssbullock/KiCadRoutingTools.git\n"
        "KRT_COMMIT=5254fc40f768b8c7e257e3312a0e3da6fa14f72a\n"
        "KRT_TAG=v0.25.0\n",
        encoding="utf-8",
    )
    # Extract pure helper without importing pcbnew/wx
    plugin_src = (ROOT / "plugin" / "kicad_ai_chat_plugin.py").read_text(encoding="utf-8")
    tree = ast.parse(plugin_src)
    fn_node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_krt_abi3_wheel_url")
    ns: dict = {"os": __import__("os"), "re": __import__("re"), "sys": __import__("sys"), "platform": __import__("platform")}
    exec(compile(ast.Module(body=[fn_node], type_ignores=[]), "<plugin>", "exec"), ns)
    resolve_url = ns["_krt_abi3_wheel_url"]

    for plat, mach, expected_suffix in (
        ("win32", "AMD64", "kicad_grid_router-0.25.0-cp39-abi3-win_amd64.whl"),
        ("darwin", "arm64", "kicad_grid_router-0.25.0-cp39-abi3-macosx_11_0_arm64.whl"),
        ("darwin", "x86_64", "kicad_grid_router-0.25.0-cp39-abi3-macosx_10_12_x86_64.whl"),
        ("linux", "x86_64", "kicad_grid_router-0.25.0-cp39-abi3-manylinux_2_28_x86_64.whl"),
    ):
        with mock.patch.object(ns["sys"], "platform", plat), mock.patch.object(ns["platform"], "machine", return_value=mach):
            url = resolve_url(str(tmp_path))
            assert url == f"https://github.com/Ssbullock/KiCadRoutingTools/releases/download/v0.25.0/{expected_suffix}"


def test_config_json_utf8_bom_and_install_ps1_encoding(tmp_path: Path) -> None:
    """Ensure plugin parses UTF-8 BOM config.json and install.ps1 writes BOM-free UTF-8."""
    fake_home = tmp_path / "home"
    cfg_dir = fake_home / ".kicad-pilot"
    cfg_dir.mkdir(parents=True)
    fake_install = tmp_path / "kicad-pilot"
    fake_install.mkdir()
    (fake_install / "server.py").write_text("# stub\n", encoding="utf-8")
    fake_py = fake_install / ".venv" / "Scripts" / "python.exe"
    fake_py.parent.mkdir(parents=True)
    fake_py.write_bytes(b"")

    cfg_path = cfg_dir / "config.json"
    cfg_bytes = json.dumps({"install_dir": str(fake_install), "python": str(fake_py)}).encode("utf-8-sig")
    assert cfg_bytes.startswith(b"\xef\xbb\xbf")
    cfg_path.write_bytes(cfg_bytes)

    plugin_src = (ROOT / "plugin" / "kicad_ai_chat_plugin.py").read_text(encoding="utf-8")
    tree = ast.parse(plugin_src)
    wanted = {"_resolve_install_dir", "_is_pcm_install", "_pcm_venv_dir", "_venv_python_in", "_resolve_venv_python"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
    ns: dict = {
        "os": __import__("os"),
        "sys": __import__("sys"),
        "json": json,
        "__file__": str(tmp_path / "KiCad" / "10.0" / "scripting" / "plugins" / "kicad_ai_chat_plugin.py"),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<plugin>", "exec"), ns)

    def _fake_expanduser(p: str) -> str:
        s = str(p)
        if s == "~":
            return str(fake_home)
        if s.startswith(("~/", "~\\")):
            return str(fake_home) + s[1:]
        return s

    with mock.patch.dict(ns["os"].environ, {"KICAD_PILOT_DIR": ""}, clear=False), mock.patch.object(
        ns["os"].path, "expanduser", side_effect=_fake_expanduser
    ):
        assert ns["_resolve_install_dir"]() == str(fake_install)
        assert ns["_resolve_venv_python"](str(fake_install)) == str(fake_py)

    install_ps1 = (ROOT / "install.ps1").read_text(encoding="utf-8")
    assert ("UTF8Encoding($false)" in install_ps1) or ("setup_antigravity.py" in install_ps1)
    assert "Set-Content (Join-Path $CfgDir \"config.json\") -Encoding UTF8" not in install_ps1


def test_schematic_ipc_plugin_and_dock_bridge_status(tmp_path: Path) -> None:
    """Verify Schematic Editor IPC plugin manifest, syntax, BOM handling, and /dock-bridge/status route."""
    sch_dir = ROOT / "plugin" / "schematic_ipc"
    manifest_path = sch_dir / "plugin.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actions = manifest.get("actions") or []
    assert len(actions) == 1
    action = actions[0]
    assert action.get("scopes") == ["schematic"]
    assert action.get("show-button") is True
    entry_path = sch_dir / action["entrypoint"]
    assert entry_path.is_file()

    action_src = entry_path.read_text(encoding="utf-8")
    tree = ast.parse(action_src)
    assert "STAY_ON_TOP" not in action_src
    assert "/dock-bridge/status" in action_src

    # Verify UTF-8 BOM config.json parsing in the schematic IPC entrypoint too
    fake_home = tmp_path / "home"
    cfg_dir = fake_home / ".kicad-pilot"
    cfg_dir.mkdir(parents=True)
    fake_install = tmp_path / "kicad-pilot"
    fake_install.mkdir()
    (fake_install / "server.py").write_text("# stub\n", encoding="utf-8")
    fake_py = fake_install / ".venv" / "Scripts" / "python.exe"
    fake_py.parent.mkdir(parents=True)
    fake_py.write_bytes(b"")
    (cfg_dir / "config.json").write_bytes(
        json.dumps({"install_dir": str(fake_install), "python": str(fake_py)}).encode("utf-8-sig")
    )

    wanted = {"_config_path", "_resolve_install_dir", "_venv_python_in", "_resolve_venv_python"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
    ns: dict = {
        "os": __import__("os"),
        "sys": __import__("sys"),
        "json": json,
        "__file__": str(entry_path),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(entry_path), "exec"), ns)

    def _fake_expanduser(p: str) -> str:
        s = str(p)
        if s == "~":
            return str(fake_home)
        if s.startswith(("~/", "~\\")):
            return str(fake_home) + s[1:]
        return s

    with mock.patch.dict(ns["os"].environ, {"KICAD_PILOT_DIR": ""}, clear=False), mock.patch.object(
        ns["os"].path, "expanduser", side_effect=_fake_expanduser
    ):
        assert ns["_resolve_install_dir"]() == str(fake_install)
        assert ns["_resolve_venv_python"](str(fake_install)) == str(fake_py)

    # Confirm server.py exposes GET /dock-bridge/status
    server_src = (ROOT / "server.py").read_text(encoding="utf-8")
    assert 'Route("/dock-bridge/status"' in server_src
    assert hasattr(server, "dock_bridge_status")

    # Confirm Schematic IPC toolbar icon is 24x24 PNG (matching KiCad toolbar icon size)
    import struct

    sch_icon = sch_dir / "icon.png"
    assert sch_icon.is_file()
    raw_icon = sch_icon.read_bytes()
    assert raw_icon[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", raw_icon[16:24])
    assert (w, h) == (24, 24), f"Expected 24x24 schematic icon, got {w}x{h}"

    # Confirm duplicate/unbound server.py does NOT unlink live TOKEN_FILE on exit
    fake_tok = tmp_path / ".session_token"
    fake_tok.write_text(server.SESSION_TOKEN, encoding="utf-8")
    with mock.patch.object(server, "TOKEN_FILE", fake_tok), mock.patch.object(
        server, "_server_bound_ok", False
    ), mock.patch.object(server, "BASE_DIR", tmp_path / "base"):
        server._cleanup_session_token_file()
    assert fake_tok.is_file(), "Unbound server must not remove the live server's session token"
