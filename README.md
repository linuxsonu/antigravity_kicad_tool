# KiCad Antigravity MCP

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![KiCad 9/10](https://img.shields.io/badge/KiCad-9.0%20%7C%2010.0-green.svg)](https://www.kicad.org/)
[![MCP Stdio](https://img.shields.io/badge/MCP-55%20Tools%20(stdio)-orange.svg)](https://modelcontextprotocol.io/)

Complete open-source mirror of **KiCad Pilot** — combining the **55-tool KiCad 9/10 live IPC + `kicad-cli` MCP server**, the **native docked KiCad `AI Chat` UI** (with Cursor-style Tab Assist, `Cmd+K` inline edits, `Shift+D` Stamp-and-Chain replication, and Review Changes diffs), and the **KiCad PCM packager** — packaged with turnkey **Google Antigravity** auto-setup, an optional Antigravity plugin bundle, enhanced Windows `kicad-cli` discovery, and stdio/IPC diagnostics.

![KiCad Pilot live demo: group move with rerouting, multi-channel replication, and per-change diff review inside KiCad](docs/screenshots/demo.gif)

---

## Table of Contents

- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick Start (1-Command Setup)](#quick-start-1-command-setup)
- [Using the Docked KiCad `AI Chat` Plugin & Tab Assist](#using-the-docked-kicad-ai-chat-plugin--tab-assist)
- [Manual Setup in Antigravity](#manual-setup-in-antigravity)
- [Optional Antigravity Plugin Bundle](#optional-antigravity-plugin-bundle)
- [Verify Your Connection](#verify-your-connection)
- [Tool Reference (55 Consolidated MCP Tools)](#tool-reference-55-consolidated-mcp-tools)
- [Environment Variables](#environment-variables)
- [Troubleshooting](#troubleshooting)
- [Development & Tests](#development--tests)
- [Open-Source License & Compliance](#open-source-license--compliance)

---

## Architecture

```text
┌───────────────────────────┐    ┌─────────────────────────────────────────┐
│    Google Antigravity     │    │     KiCad 9/10 PCB & Schematic UI       │
│  (App / IDE / agy CLI)    │    │  • Native Docked "AI Chat" Panel        │
└─────────────┬─────────────┘    │  • Tab Assist, Cmd+K, Shift+D Replicate │
              │ stdio JSON-RPC   └───────────────┬─────────────────────────┘
              │ mcp_config.json                  │ HTTP + SSE (127.0.0.1:8765)
              │                                  │ Host/Origin + Session Token
              │                    ┌─────────────▼─────────────┐
              │                    │  server.py + ui.html      │
              │                    │  agent_runner.py (BYOK /  │
              │                    │  Claude / Codex / agy)    │
              │                    └─────────────┬─────────────┘
              ▼                                  ▼
┌──────────────────────────────────────────────────────────┐
│                 mcp_server.py (55 Tools)                 │
│  • Pure KiCad 9/10 IPC API (live RAM, non-destructive)   │
│  • Atomic Change Journal & Checkpoints                   │
│  • Optional Rust A* & Dubins Diff-Pair Autorouter        │
│  • kicad-cli ERC / DRC / BOM / Gerber / 3D Render        │
└──────────────────────────┬───────────────────────────────┘
                           │
                           ▼
           KiCad 9/10 IPC Socket + kicad-cli
```

- **Full Parity Setup:** One command configures **both** Antigravity (`mcp_config.json`) and the docked KiCad **`AI Chat`** plugin (`~/.kicad-pilot/config.json` + `KiCad/{10.0,9.0}/scripting/plugins/kicad_ai_chat_plugin.py`). Pass `--mcp-only` / `-McpOnly` if you only want the headless MCP server.
- **Non-destructive live PCB editing:** Board edits apply in KiCad RAM via the official KiCad 9/10 IPC API (`kicad-python` / `kipy`) — tools never overwrite your `.kicad_pcb` on disk.
- **Smart Windows discovery:** Auto-detects `kicad-cli.exe` via `KICAD_CLI`, `PATH`, `Program Files`, Windows Registry (`App Paths` / `Uninstall`), and custom drive roots (`C:`, `D:`, `E:` `\KiCad`).

---

## Prerequisites

- **KiCad 9.0 or 10.0** with IPC API enabled:
  **KiCad → Preferences → Plugins → ☑ Enable KiCad API**
- **Python 3.10+** (on Windows, install from python.org — avoid the Microsoft Store alias stub)
- **Google Antigravity** (App, IDE, or `agy` CLI)
- *(Linux only, for the docked `AI Chat` WebView panel)* `sudo apt install python3-wxgtk-webview4.0`
- *(Optional)* Git + Rust toolchain only if enabling the optional `KiCadRoutingTools` autorouter (`--with-router`; prebuilt wheels are downloaded automatically when available)

---

## Quick Start (1-Command Setup)

### Windows (PowerShell)

```powershell
git clone https://github.com/<YOUR_ORG>/kicad-antigravity-mcp.git
cd kicad-antigravity-mcp

# Full setup: Antigravity MCP + docked KiCad 'AI Chat' plugin + pinned Rust autorouter
.\install.ps1 -WithRouter

# Standard setup (without compiling/downloading Rust autorouter)
.\install.ps1

# MCP server only (skip docked KiCad 'AI Chat' plugin)
.\install.ps1 -McpOnly
```

Additional flags:
```powershell
.\install.ps1 -InstallPlugin     # Also install Antigravity plugin bundle (~/.gemini/config/plugins/)
.\install.ps1 -KicadCli "<CUSTOM_DRIVE>:\KiCad\bin\kicad-cli.exe"
.\install.ps1 -DryRun            # Preview changes without writing files
```

### macOS & Linux

```bash
git clone https://github.com/<YOUR_ORG>/kicad-antigravity-mcp.git
cd kicad-antigravity-mcp

# Full setup: Antigravity MCP + docked KiCad 'AI Chat' plugin + pinned Rust autorouter
./install.sh --with-router

# Standard setup (without autorouter)
./install.sh

# MCP server only (skip docked KiCad 'AI Chat' plugin)
./install.sh --mcp-only
```

What the installer does:
1. Creates `.venv` and installs all dependencies (`requirements.txt`).
2. Auto-detects `kicad-cli` across OS paths and Windows Registry.
3. Verifies `mcp_server.py` loads all 55 tools cleanly inside `.venv`.
4. Safely merges the server entry into `~/.gemini/antigravity/mcp_config.json` (preserving all existing MCP servers and writing a `.bak` backup first).
5. Sets `"PYTHONUTF8": "1"` automatically on Windows to prevent Unicode encoding issues on stdio.
6. Unless `--mcp-only` / `-McpOnly` is passed, writes `~/.kicad-pilot/config.json` and installs `plugin/kicad_ai_chat_plugin.py` into your KiCad 10.0 / 9.0 `scripting/plugins/` directory.

---

## Using the Docked KiCad `AI Chat` Plugin & Tab Assist

After running the full installer:
1. Open a `.kicad_pcb` in KiCad 9/10 PCB Editor.
2. Enable **Preferences → Plugins → ☑ Enable KiCad API**.
3. Click **Tools → External Plugins → AI Chat**.

Key interactive shortcuts inside PCB Editor:

| Shortcut | Action |
| --- | --- |
| **`Tab`** | Preview & cycle deterministic EE placements + cached Smart placement |
| **`Shift+Tab`** | Preview & cycle 4 routing profiles (`Planar`, `Direct`, `Aggressive`, `Smart Route`) |
| **`Space+Tab` / `Cmd+.`** | Trigger single-shot Smart Place or Smart Route |
| **`Shift+D`** | Stamp-and-Chain channel replication |
| **`R` / `F`** *(stamping)* | Rotate 90° CCW (`R`) or mirror & flip `F.Cu ↔ B.Cu` (`F`) |
| **`Left-Click` / `Enter`** | Commit active preview |
| **`Right-Click` / `Esc`** | Cancel and revert cleanly |
| **`Cmd+K` / `Ctrl+K`** | Open floating Inline Edit bar |

### Building the KiCad PCM Package

```bash
python package_pcm.py --out dist/pcm
```

---

## Manual Setup in Antigravity

If you prefer editing `mcp_config.json` directly:

1. Locate your Antigravity MCP config file:
   - **Antigravity App:** Open **Plugins** in the left sidebar → **Installed** → **MCP Servers** → **Copy Config File Path**
     *(Note: In the **Knowledge Work** layout, switch **Settings → General → Interface Layout** to **Software Engineering** to view MCP Servers.)*
   - **Typical global path:** `~/.gemini/antigravity/mcp_config.json`
2. Add the server entry (templates in [`examples/`](examples/), including configs for Claude Code, Cursor, and Codex):

   **Windows** ([`examples/mcp_config.windows.json`](examples/mcp_config.windows.json)):
   ```json
   {
     "mcpServers": {
       "kicad-pilot": {
         "command": "C:\\path\\to\\kicad-antigravity-mcp\\.venv\\Scripts\\python.exe",
         "args": [
           "C:\\path\\to\\kicad-antigravity-mcp\\mcp_server.py"
         ],
         "env": {
           "KICAD_CLI": "C:\\Program Files\\KiCad\\10.0\\bin\\kicad-cli.exe",
           "PYTHONUTF8": "1"
         }
       }
     }
   }
   ```

   **macOS** ([`examples/mcp_config.macos.json`](examples/mcp_config.macos.json)):
   ```json
   {
     "mcpServers": {
       "kicad-pilot": {
         "command": "/path/to/kicad-antigravity-mcp/.venv/bin/python",
         "args": [
           "/path/to/kicad-antigravity-mcp/mcp_server.py"
         ],
         "env": {
           "KICAD_CLI": "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
         }
       }
     }
   }
   ```

   **Linux** ([`examples/mcp_config.linux.json`](examples/mcp_config.linux.json)):
   ```json
   {
     "mcpServers": {
       "kicad-pilot": {
         "command": "/path/to/kicad-antigravity-mcp/.venv/bin/python",
         "args": [
           "/path/to/kicad-antigravity-mcp/mcp_server.py"
         ],
         "env": {
           "KICAD_CLI": "/usr/bin/kicad-cli"
         }
       }
     }
   }
   ```

3. Reload MCP servers:
   - **Antigravity App / IDE:** Restart or reload from **Plugins → Installed → MCP Servers**.
   - **Antigravity CLI:** Run `/mcp` to inspect and restart connected servers.

---

## Optional Antigravity Plugin Bundle

Passing `--install-plugin` (or `-InstallPlugin`) installs [`antigravity-plugin/`](antigravity-plugin/) into `~/.gemini/config/plugins/kicad-antigravity-mcp/` containing `plugin.json`, resolved `mcp_config.json`, `rules/AGENTS.md`, and `skills/kicad-live-workflow/SKILL.md`.

> Tip: Install either globally via `mcp_config.json` **or** via `--install-plugin` (using `--skip-config` with `--install-plugin`) to avoid registering the same server twice.

---

## Verify Your Connection

```powershell
# Full check (packages + kicad-cli + real stdio MCP handshake + live KiCad IPC ping):
.\.venv\Scripts\python.exe scripts\verify_connection.py

# Offline check (without KiCad open):
.\.venv\Scripts\python.exe scripts\verify_connection.py --skip-kicad
```

Expected output:
```text
[OK]   Python 3.11.x with all required packages (9/9)
[OK]   kicad-cli: ... (9.0.x / 10.0.x)
[OK]   MCP stdio JSON-RPC handshake succeeded (55 tools discovered)
[OK]   Live KiCad IPC connection verified (ping succeeded)
```

---

## Tool Reference (55 Consolidated MCP Tools)

| Category | Count | Tools |
| --- | :---: | --- |
| **Placement, Alignment & Channel Replication** | 8 | `get_board_summary`, `find_footprints`, `inspect_context`, `get_net_connections`, `move_footprints`, `place_parts`, `optimize_placement`, `replicate_channel` |
| **Routing, Autorouting & Trace Polish** | 11 | `get_design_rules`, `set_net_classes`, `get_tracks_and_vias`, `route_manual`, `edit_tracks`, `delete_tracks_and_vias`, `inspect_unrouted`, `autoroute`, `measure_nets`, `polish_traces`, `tune_trace_length` |
| **Zones, Planes, Keepouts & Outline** | 5 | `manage_zones`, `stitch_ground`, `split_power_plane`, `edit_board_outline`, `fanout_ic` |
| **Signal Integrity, Audits & Verification** | 5 | `run_verification`, `run_design_audit`, `analyze_stackup_and_impedance`, `audit_reference_planes`, `get_datasheet` |
| **Board Checkpoints & Vision** | 5 | `checkpoint_board`, `diff_since_checkpoint`, `rollback_board`, `render_board`, `highlight_in_kicad` |
| **Footprint, Silkscreen, 3D & Fab Export** | 4 | `edit_footprints`, `manage_silkscreen`, `manage_3d_models`, `export_jlcpcb_fab` |
| **Schematic Capture, Sync & Libraries** | 12 | `get_schematic_summary`, `inspect_schematic_part`, `find_schematic_pcb_mismatches`, `update_schematic_symbol_property`, `add_schematic_symbol`, `add_schematic_wires`, `duplicate_schematic_circuit`, `move_schematic_circuit`, `delete_schematic_items`, `rename_schematic_net_labels`, `search_kicad_libraries`, `inspect_library_symbol` |
| **Co-Design, Floorplanning & Solvers** | 5 | `board_plan`, `pin_swaps`, `sync_firmware_pinout`, `semantic_block_sync`, `solve_component_values` |

---

## Environment Variables

| Variable | Description | Default |
| --- | --- | --- |
| `KICAD_CLI` | Explicit path to `kicad-cli` / `kicad-cli.exe` | Auto-detected |
| `PYTHONUTF8` | Forces UTF-8 stdio encoding on Windows (recommended: `"1"`) | Set by installer on Windows |
| `KICAD_ROUTING_TOOLS_DIR` | Path to optional `KiCadRoutingTools` checkout | `./vendor/KiCadRoutingTools` |
| `KICAD_PILOT_DIR` | Override install directory used by the docked KiCad plugin | Read from `~/.kicad-pilot/config.json` |
| `KICAD_PILOT_PORT` | Local port for the docked `AI Chat` backend server | `8765` |
| `KICAD_MCP_DATASHEET_DIR` | Shared global cache directory for downloaded PDF datasheets | `~/.kicad-mcp/datasheets` |
| `KICAD_PILOT_LEGACY_TOOLS` | Set to `1` to expose legacy unconsolidated tool aliases | `0` |

---

## Troubleshooting

- **Unicode / encoding crashes on Windows:** Ensure `"PYTHONUTF8": "1"` is present in your `mcp_config.json` `env` block.
- **`kicad-cli` not found (custom install drive):** Auto-discovery checks Windows Registry and `<DRIVE>:\KiCad` (`C:`, `D:`, `E:`), or pass `--kicad-cli "<PATH>\kicad-cli.exe"` / set `KICAD_CLI` in `env`.
- **KiCad IPC connection refused:** Open KiCad 9/10 PCB Editor, open a `.kicad_pcb` board, and confirm **Preferences → Plugins → ☑ Enable KiCad API** is checked. Restart KiCad after enabling it.
- **"KiCad PCB Editor is currently busy":** An interactive tool or modal dialog (like DRC or Properties) is open in KiCad. Click the canvas, press `Esc`, close the dialog, and retry.
- **Schematic write blocked (unsaved changes):** Schematic tools refuse to overwrite `.kicad_sch` while unsaved editor changes or a newer `_autosave-*` file exist. Save (`Ctrl+S`) or discard edits in Schematic Editor first.

---

## Development & Tests

```bash
python -m unittest discover -s tests -p "test_mcp_and_setup.py" -v
python -m pytest tests -q --ignore=tests/test_krt_fork_integration.py
python scripts/verify_connection.py --skip-kicad
python package_pcm.py --out dist/pcm
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

## Open-Source License & Compliance

Released under the [MIT License](LICENSE). Full attribution and the audited dependency table are in [NOTICE.md](NOTICE.md).

- **100% Open Source:** Zero proprietary/enterprise CAD SDKs (no SolidWorks, NX, Creo, Altium, Allegro, CATIA, or GemCAD dependencies), zero closed-source binaries, and zero external CDN scripts in `ui.html`.
- **Upstream Attribution:** Complete mirror of the MIT-licensed [`Ssbullock/kicad-pilot`](https://github.com/Ssbullock/kicad-pilot) codebase (including `docs/screenshots/*` and PCM assets), plus optional pinned [`KiCadRoutingTools`](https://github.com/Ssbullock/KiCadRoutingTools) (`Copyright (c) 2026 drandyhaas`, MIT License — not vendored in git; fetched only with `--with-router`).
- **Audited Runtime Dependencies:** All 44 Python packages verified in this stack are OSI-approved permissive or unmodified weak-copyleft licenses (**MIT**, **BSD-3-Clause**, **Apache-2.0**, **MIT-CMU**, **PSF**, and unmodified **`certifi` MPL-2.0**) — **zero GPL/AGPL Python packages**.
- **KiCad (`GPLv3+`) Runtime Boundary:** Pure MCP mode (`--mcp-only`) imports **zero `pcbnew` / SWIG bindings** (IPC via MIT `kicad-python` + `kicad-cli` subprocess only). Only `plugin/kicad_ai_chat_plugin.py` (optional docked GUI `ActionPlugin`) and `tools/_pcbnew_headless_worker.py` (opt-in `KICAD_PILOT_HEADLESS_PCB` eval worker) import `pcbnew` at runtime. MIT is explicitly GPLv3-compatible.
- **Publishing Your Own Fork / PCM Release:** Before publishing a custom KiCad PCM feed from a fork, update `identifier`, `author`, and `resources` in [`pcm/metadata.json`](pcm/metadata.json) and pass `--repo <YOUR_ORG>/<YOUR_REPO>` to [`package_pcm.py`](package_pcm.py) so your package does not collide with upstream `com.github.ssbullock.kicad-pilot`.
- **Trademarks:** This is an independent open-source project. *KiCad*, *Google Antigravity*, *Claude*, *Cursor*, and *OpenAI* are trademarks of their respective owners; this project is not affiliated with or endorsed by them.
