"""Unit tests for kicad-antigravity-mcp server, Antigravity setup, and repo hygiene."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath

REPO_DIR = Path(__file__).resolve().parent.parent
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from scripts import setup_antigravity  # noqa: E402


class TestMcpAndSetup(unittest.TestCase):
    def test_mcp_server_loads_55_tools(self) -> None:
        import mcp_server

        self.assertEqual(len(mcp_server.ACTIVE_MCP_TOOLS), 55)
        tm = getattr(mcp_server.mcp, "_tool_manager", None)
        if tm is not None and callable(getattr(tm, "list_tools", None)):
            tools = tm.list_tools()
            self.assertEqual(len(tools), 55)
            for tool in tools:
                params = getattr(tool, "parameters", None)
                self.assertIsInstance(params, dict, f"Tool {tool.name} parameters must be a dict")
                self.assertNotIn("title", params, f"Tool {tool.name} should have slimmed top-level title")

    def test_stdio_mcp_handshake(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_DIR / "scripts" / "verify_connection.py"), "--skip-kicad"],
            cwd=str(REPO_DIR),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"verify_connection.py failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )
        self.assertIn("55 tools discovered", proc.stdout)

    def test_setup_config_merge_preserves_existing_and_creates_backup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "mcp_config.json"
            original = {
                "mcpServers": {
                    "playwright": {
                        "command": "npx.cmd",
                        "args": ["-y", "@playwright/mcp@latest"],
                    }
                }
            }
            cfg_path.write_text(json.dumps(original, indent=2), encoding="utf-8")

            entry = setup_antigravity.build_server_entry(
                venv_python=Path(r"C:\repo\.venv\Scripts\python.exe"),
                mcp_server_path=Path(r"C:\repo\mcp_server.py"),
                kicad_cli=r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe",
                platform_name="win32",
            )
            setup_antigravity.merge_mcp_config(cfg_path, "kicad-pilot", entry, dry_run=False)

            backup_path = cfg_path.with_suffix(".json.bak")
            self.assertTrue(backup_path.exists(), "Expected .bak backup to be created")
            self.assertEqual(json.loads(backup_path.read_text(encoding="utf-8")), original)

            updated = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertIn("playwright", updated["mcpServers"])
            self.assertIn("kicad-pilot", updated["mcpServers"])
            self.assertEqual(updated["mcpServers"]["kicad-pilot"]["env"]["PYTHONUTF8"], "1")
            self.assertEqual(
                updated["mcpServers"]["kicad-pilot"]["env"]["KICAD_CLI"],
                r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe",
            )

    def test_setup_dry_run_does_not_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "mcp_config.json"
            original_text = '{"mcpServers": {"existing": {"command": "echo"}}}\n'
            cfg_path.write_text(original_text, encoding="utf-8")

            entry = setup_antigravity.build_server_entry(
                venv_python=PurePosixPath("/repo/.venv/bin/python"),
                mcp_server_path=PurePosixPath("/repo/mcp_server.py"),
                kicad_cli="/usr/bin/kicad-cli",
                platform_name="linux",
            )
            setup_antigravity.merge_mcp_config(cfg_path, "kicad-pilot", entry, dry_run=True)

            self.assertEqual(cfg_path.read_text(encoding="utf-8"), original_text)
            self.assertFalse(cfg_path.with_suffix(".json.bak").exists())

    def test_render_plugin_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "kicad-antigravity-mcp"
            entry = setup_antigravity.build_server_entry(
                venv_python=PurePosixPath("/opt/kicad-mcp/.venv/bin/python"),
                mcp_server_path=PurePosixPath("/opt/kicad-mcp/mcp_server.py"),
                kicad_cli="/usr/bin/kicad-cli",
                platform_name="linux",
            )
            setup_antigravity.render_plugin_bundle(REPO_DIR, target, "kicad-pilot", entry, dry_run=False)

            manifest = json.loads((target / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], "kicad-antigravity-mcp")

            mcp_cfg_text = (target / "mcp_config.json").read_text(encoding="utf-8")
            self.assertNotIn("__", mcp_cfg_text)
            mcp_cfg = json.loads(mcp_cfg_text)
            self.assertEqual(mcp_cfg["mcpServers"]["kicad-pilot"]["command"], "/opt/kicad-mcp/.venv/bin/python")

            self.assertTrue((target / "rules" / "AGENTS.md").exists())
            self.assertTrue((target / "skills" / "kicad-live-workflow" / "SKILL.md").exists())

    def test_install_kicad_docked_plugin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            fake_docs = Path(tmp) / "docs"
            (fake_docs / "KiCad" / "10.0").mkdir(parents=True)

            dry_res = setup_antigravity.install_kicad_docked_plugin(
                repo_dir=REPO_DIR,
                venv_python=PurePosixPath("/opt/kicad-mcp/.venv/bin/python"),
                home_dir=fake_home,
                docs_dir=fake_docs,
                platform_name="win32",
                dry_run=True,
            )
            self.assertFalse((fake_home / ".kicad-pilot" / "config.json").exists())
            self.assertEqual(len(dry_res["installed_paths"]), 1)
            self.assertEqual(len(dry_res["installed_schematic_paths"]), 1)

            res = setup_antigravity.install_kicad_docked_plugin(
                repo_dir=REPO_DIR,
                venv_python=PurePosixPath("/opt/kicad-mcp/.venv/bin/python"),
                home_dir=fake_home,
                docs_dir=fake_docs,
                platform_name="win32",
                dry_run=False,
            )
            cfg_path = fake_home / ".kicad-pilot" / "config.json"
            self.assertTrue(cfg_path.exists())
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertEqual(cfg["install_dir"], str(REPO_DIR))
            self.assertEqual(cfg["python"], "/opt/kicad-mcp/.venv/bin/python")
            self.assertTrue((fake_docs / "KiCad" / "10.0" / "scripting" / "plugins" / "kicad_ai_chat_plugin.py").exists())
            self.assertEqual(len(res["installed_paths"]), 1)
            sch_dir = fake_docs / "KiCad" / "10.0" / "plugins" / "kicad_pilot_schematic"
            self.assertTrue((sch_dir / "plugin.json").exists())
            self.assertTrue((sch_dir / "kicad_pilot_schematic_action.py").exists())
            self.assertTrue((sch_dir / "requirements.txt").exists())
            self.assertTrue((sch_dir / "icon.png").exists())
            self.assertEqual(len(res["installed_schematic_paths"]), 1)

    def test_docked_server_and_plugin_import(self) -> None:
        import agent_runner
        import server

        self.assertTrue(hasattr(server, "app") or callable(getattr(server, "main", None)))
        self.assertIsNotNone(agent_runner)

    def test_no_personal_paths_in_repo(self) -> None:
        forbidden = [
            "sonu" + " singh",
            "D:" + "\\kicad",
            "D:" + "/kicad",
        ]
        skip_dirs = {".git", ".venv", "__pycache__", "vendor", ".editor_state", ".renders", ".attachments"}
        skip_files = {
            ".mcp_runtime_config.json",
            ".session_token",
            ".conversations.json",
            ".change_journal.jsonl",
            ".turn_baselines.json",
            ".plan_mode_state.json",
            ".sch_reload_request.json",
        }
        offenders: list[str] = []
        for path in REPO_DIR.rglob("*"):
            if path.is_dir() or path.name in skip_files or any(part in skip_dirs for part in path.parts):
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            low = content.lower()
            for token in forbidden:
                if token.lower() in low:
                    offenders.append(f"{path.relative_to(REPO_DIR)} contains {token!r}")
        self.assertEqual(offenders, [], f"Personal/machine-specific paths found: {offenders}")


if __name__ == "__main__":
    unittest.main()
