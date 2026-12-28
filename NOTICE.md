# Third-Party Notices & Attribution

This repository mirrors the full MIT-licensed **KiCad Pilot** suite together with turnkey **Google Antigravity** setup automation, an optional Antigravity plugin bundle, enhanced Windows `kicad-cli` auto-discovery, and stdio/IPC diagnostics.

## Upstream Open-Source Projects

### KiCad Pilot
- **Repository:** https://github.com/Ssbullock/kicad-pilot
- **License:** MIT License (`Copyright (c) 2026 KiCad Pilot Contributors`)
- **Components included:** Complete codebase — `mcp_server.py`, all `tools/*.py` (including `ghost_tab.py`, `smart_tab.py`, `style_profile.py`), docked KiCad `AI Chat` UI (`server.py`, `ui.html`, `agent_runner.py`, `plugin/`), PCM packager (`package_pcm.py`, `pcm/`), `docs/`, `evals/`, upstream `tests/`, `examples/`, and `router.lock`.
- **Modifications / Additions:**
  - Enhanced `tools/ipc_client.py` Windows `kicad-cli.exe` auto-discovery to also inspect Windows Registry (`App Paths` / `Uninstall`) and common custom drive root paths (`<DRIVE>:\KiCad`, checked across `C:`, `D:`, `E:`).
  - Added `scripts/setup_antigravity.py`, `scripts/verify_connection.py`, `antigravity-plugin/`, `examples/mcp_config.{windows,macos,linux}.json`, and `tests/test_mcp_and_setup.py`.
  - Updated `install.ps1` and `install.sh` to drive the unified Antigravity + KiCad docked plugin installer.

### KiCadRoutingTools (Optional External Dependency)
- **Repository:** https://github.com/Ssbullock/KiCadRoutingTools (pinned in `router.lock`)
- **Usage:** Not bundled in this repository. Only fetched into `vendor/KiCadRoutingTools/` when a user explicitly runs setup with `--with-router` / `-WithRouter` to enable Rust A\* and Dubins differential-pair autorouting.
