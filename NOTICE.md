# Third-Party Notices & Attribution

This repository packages a pure-MCP distribution of the KiCad 9/10 live IPC + `kicad-cli` server together with Google Antigravity setup automation, diagnostics, plugin packaging, and documentation.

## Upstream Open-Source Projects

### KiCad Pilot
- **Repository:** https://github.com/Ssbullock/kicad-pilot
- **License:** MIT License (`Copyright (c) 2026 KiCad Pilot Contributors`)
- **Components included:** `mcp_server.py`, `router.lock`, and the pure-MCP modules under `tools/` (excluding docked web-UI modules `ghost_tab.py`, `smart_tab.py`, and `style_profile.py`).
- **Modifications:** Enhanced `tools/ipc_client.py` Windows `kicad-cli.exe` auto-discovery to also inspect Windows Registry (`App Paths` / `Uninstall`) and common custom drive root paths (`<DRIVE>:\KiCad`, checked across `C:`, `D:`, `E:`).

### KiCadRoutingTools (Optional External Dependency)
- **Repository:** https://github.com/Ssbullock/KiCadRoutingTools (pinned in `router.lock`)
- **Usage:** Not bundled in this repository. Only fetched into `vendor/KiCadRoutingTools/` when a user explicitly runs setup with `--with-router` / `-WithRouter` to enable Rust A\* and Dubins differential-pair autorouting.
