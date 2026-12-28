# Third-Party Notices & Open-Source License Audit

This repository mirrors the full MIT-licensed **KiCad Pilot** suite together with turnkey **Google Antigravity** setup automation, an optional Antigravity plugin bundle, enhanced Windows `kicad-cli` auto-discovery, and stdio/IPC diagnostics.

All tracked files are open source with **zero proprietary/enterprise CAD SDKs**, **zero closed-source binaries**, and **zero external CDN scripts** in `ui.html`.

---

## Upstream Open-Source Projects

### KiCad Pilot
- **Repository:** https://github.com/Ssbullock/kicad-pilot
- **License:** MIT License (`Copyright (c) 2026 KiCad Pilot Contributors`)
- **Components included:** Complete codebase (`mcp_server.py`, all `tools/*.py` including `ghost_tab.py`, `smart_tab.py`, and `style_profile.py`), docked KiCad `AI Chat` UI (`server.py`, `ui.html`, `agent_runner.py`, `plugin/`), PCM packager and metadata/icon (`package_pcm.py`, `pcm/`), documentation and screenshots (`docs/`, `docs/screenshots/*`), `evals/`, upstream `tests/`, `examples/`, and `router.lock`.
- **Modifications / Additions:**
  - Enhanced `tools/ipc_client.py` Windows `kicad-cli.exe` auto-discovery to also inspect Windows Registry (`App Paths` / `Uninstall`) and common custom drive root paths (`<DRIVE>:\KiCad`, checked across `C:`, `D:`, `E:`).
  - Added `scripts/setup_antigravity.py`, `scripts/verify_connection.py`, `antigravity-plugin/`, `examples/mcp_config.{windows,macos,linux}.json`, and `tests/test_mcp_and_setup.py`.
  - Updated `install.ps1` and `install.sh` to drive the unified Antigravity + KiCad docked plugin installer.

### KiCadRoutingTools (Optional External Dependency)
- **Original Author / License:** MIT License (`Copyright (c) 2026 drandyhaas`)
- **Pinned Fork:** https://github.com/Ssbullock/KiCadRoutingTools (pinned by commit SHA in `router.lock`)
- **Rust Crate Dependencies (`grid_router`):** `pyo3`, `numpy`, `rustc-hash` (MIT / Apache-2.0)
- **Usage:** Not vendored in this repository. Only fetched into `vendor/KiCadRoutingTools/` when a user explicitly runs setup with `--with-router` / `-WithRouter` to enable Rust A\* and Dubins differential-pair autorouting.

---

## Audited Python Runtime Dependencies

All 44 runtime Python packages verified in this stack are OSI-approved permissive or unmodified weak-copyleft licenses (**zero GPL/AGPL Python packages**):

| Package | License | Role |
| --- | --- | --- |
| `kicad-python` (`kipy`) | MIT | Official KiCad 9/10 IPC API client |
| `mcp` | MIT | Model Context Protocol stdio server SDK |
| `pydantic` | MIT | Schema & validation models |
| `starlette` | BSD-3-Clause | Local HTTP backend framework (`server.py`) |
| `uvicorn` | BSD-3-Clause | Local ASGI server (`server.py`) |
| `sse-starlette` | BSD-3-Clause | Server-Sent Events streaming (`server.py`) |
| `python-multipart` | Apache-2.0 | Local file upload parsing (`server.py`) |
| `pillow` | MIT-CMU | Image rendering/processing |
| `pypdf` | BSD-3-Clause | PDF datasheet text extraction |
| `requests` | Apache-2.0 | HTTP client for datasheet fetching / BYOK APIs |
| `numpy` | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | Geometry & numerical math |
| `shapely` | BSD-3-Clause | Planar polygon & clearance geometry |
| `scipy` | BSD-3-Clause | Spatial & optimization routines |
| `pynng` | MIT | IPC transport used by `kicad-python` |
| `protobuf` | BSD-3-Clause | Wire format used by `kicad-python` |
| `cryptography` | Apache-2.0 OR BSD-3-Clause | TLS/crypto support |
| `pywin32` | PSF | Windows OS integration (Windows only) |
| `certifi` | MPL-2.0 | Unmodified CA certificate bundle (PyPI dependency) |

---

## KiCad & `pcbnew` (GPLv3+) Runtime Boundary

KiCad itself is licensed under **GPLv3+**.

- **Pure MCP mode (`mcp_server.py` / `--mcp-only`):** Imports **zero `pcbnew` / SWIG bindings**. It communicates strictly via the MIT-licensed `kicad-python` IPC API and invokes `kicad-cli` as an external subprocess.
- **Optional runtime `pcbnew` integration:** Only two files touch KiCad's `pcbnew` module at runtime:
  1. `plugin/kicad_ai_chat_plugin.py` — registers the optional docked `AI Chat` `ActionPlugin` inside KiCad's GUI (since KiCad 9/10's IPC API does not yet provide a dockable `wxAuiManager` WebView hook).
  2. `tools/_pcbnew_headless_worker.py` — opt-in headless worker invoked only when `KICAD_PILOT_HEADLESS_PCB` is explicitly set (used by `evals/`).
- The **MIT License** is explicitly **GPLv3-compatible**, so redistributing this repository under MIT alongside runtime interaction with KiCad is compliant.

---

## Note for Fork Maintainers (PCM Identifier)

`pcm/metadata.json` and `package_pcm.py` retain the upstream identifier (`com.github.ssbullock.kicad-pilot`) and repository URLs by default. If you publish your own KiCad PCM feed or release fork, update `identifier`, `author`, `resources`, and pass `--repo <YOUR_ORG>/<YOUR_REPO>` to `package_pcm.py` to avoid colliding with upstream packages.
