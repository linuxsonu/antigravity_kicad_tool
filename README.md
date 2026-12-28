# KiCad Antigravity MCP

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![KiCad 9/10](https://img.shields.io/badge/KiCad-9.0%20%7C%2010.0-green.svg)](https://www.kicad.org/)
[![MCP Stdio](https://img.shields.io/badge/MCP-55%20Tools%20(stdio)-orange.svg)](https://modelcontextprotocol.io/)

Open-source, pure-MCP **KiCad 9/10** server (**55 tools**) packaged with turnkey **Google Antigravity** setup automation, optional **Antigravity plugin bundle**, cross-platform `kicad-cli` auto-discovery (including Windows Registry & custom drives), and live stdio/IPC verification diagnostics.

Built on the MIT-licensed [kicad-pilot](https://github.com/Ssbullock/kicad-pilot) MCP engine — stripped of docked web-UI dependencies so it installs cleanly in seconds and connects straight to Antigravity (or any stdio MCP client).

---

## Architecture

```text
┌─────────────────────────┐
│   Google Antigravity    │
│  (App / IDE / agy CLI)  │
└────────────┬────────────┘
             │ stdio (JSON-RPC 2.0)
             │ mcp_config.json / plugin bundle
┌────────────▼────────────┐
│      mcp_server.py      │
│  • 55 Consolidated Tools│
│  • Pure KiCad IPC API   │
│  • Change Journal/Undo  │
│  • Stdio-safe logging   │
└──────┬────────────┬─────┘
       │            │
       │ IPC API    │ Subprocess CLI
       │ (kipy)     │ (kicad-cli)
┌──────▼──────┐  ┌──▼──────────────────┐
│ KiCad 9/10  │  │ ERC / DRC / Export  │
│ PCB Editor  │  │ SVG / Gerber / BOM  │
│ (live RAM)  │  │ + .kicad_sch edits  │
└─────────────┘  └─────────────────────┘
```

- **Non-destructive live PCB editing:** Board edits apply in KiCad RAM via the official KiCad 9/10 IPC API (`kicad-python` / `kipy`) — tools never overwrite your `.kicad_pcb` on disk.
- **Zero SWIG (`pcbnew`) required by default:** Pure IPC + `kicad-cli`.
- **Clean stdout framing:** `mcp_server.py` redirects accidental prints to `stderr` so stdio JSON-RPC never breaks.
- **Smart Windows discovery:** Auto-detects `kicad-cli.exe` via `KICAD_CLI`, `PATH`, `Program Files`, Windows Registry (`App Paths` / `Uninstall`), and custom drive roots (`C:`, `D:`, `E:` `\KiCad`).

---

## Prerequisites

- **KiCad 9.0 or 10.0** with IPC API enabled:
  **KiCad → Preferences → Plugins → ☑ Enable KiCad API**
- **Python 3.10+** (on Windows, install from python.org — avoid the Microsoft Store alias stub)
- **Google Antigravity** (App, IDE, or `agy` CLI)
- *(Optional)* Git + Rust toolchain only if enabling the optional `KiCadRoutingTools` autorouter (`--with-router`; prebuilt wheels are downloaded automatically when available)

---

## Quick Start (1-Command Setup)

### Windows (PowerShell)

```powershell
git clone https://github.com/<YOUR_ORG>/kicad-antigravity-mcp.git
cd kicad-antigravity-mcp
.\install.ps1
```

Optional flags:
```powershell
.\install.ps1 -InstallPlugin     # Also install Antigravity plugin bundle (~/.gemini/config/plugins/)
.\install.ps1 -WithRouter        # Also install pinned KiCadRoutingTools Rust A* autorouter
.\install.ps1 -KicadCli "<CUSTOM_DRIVE>:\KiCad\bin\kicad-cli.exe"
.\install.ps1 -DryRun            # Preview mcp_config.json diff without writing files
```

### macOS & Linux

```bash
git clone https://github.com/<YOUR_ORG>/kicad-antigravity-mcp.git
cd kicad-antigravity-mcp
./install.sh
```

Optional flags:
```bash
./install.sh --install-plugin    # Also install Antigravity plugin bundle
./install.sh --with-router       # Also install pinned KiCadRoutingTools Rust A* autorouter
./install.sh --kicad-cli /path/to/kicad-cli
./install.sh --dry-run           # Preview mcp_config.json diff without writing files
```

What the installer does:
1. Creates `.venv` and installs minimal pure-MCP dependencies (`requirements.txt`).
2. Auto-detects `kicad-cli` across OS paths and Windows Registry.
3. Verifies `mcp_server.py` loads all 55 tools cleanly inside `.venv`.
4. Safely merges the server entry into `~/.gemini/antigravity/mcp_config.json` (preserving all existing MCP servers and writing a `.bak` backup first).
5. Sets `"PYTHONUTF8": "1"` automatically on Windows to prevent Unicode encoding issues on stdio.

---

## Manual Setup in Antigravity

If you prefer editing `mcp_config.json` directly:

1. Locate your Antigravity MCP config file:
   - **Antigravity App:** Open **Plugins** in the left sidebar → **Installed** → **MCP Servers** → **Copy Config File Path**
     *(Note: In the **Knowledge Work** layout, switch **Settings → General → Interface Layout** to **Software Engineering** to view MCP Servers.)*
   - **Typical global path:** `~/.gemini/antigravity/mcp_config.json`
2. Add the server entry (templates available in [`examples/`](examples/)):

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

Passing `--install-plugin` (or `-InstallPlugin`) installs [`antigravity-plugin/`](antigravity-plugin/) into `~/.gemini/config/plugins/kicad-antigravity-mcp/`:

- `plugin.json` — plugin manifest
- `mcp_config.json` — generated with your resolved `.venv` Python, `mcp_server.py`, and `kicad-cli` paths
- `rules/AGENTS.md` — non-destructive KiCad workflow rules (live IPC safety, checkpoints, unsaved schematic protection)
- `skills/kicad-live-workflow/SKILL.md` — step-by-step PCB/schematic workflow guide for Antigravity

> Tip: Install either globally via `mcp_config.json` **or** via `--install-plugin` (using `--skip-config` with `--install-plugin`) to avoid registering the same server twice.

---

## Verify Your Connection

Run the built-in diagnostic tool anytime:

```powershell
# Full check (packages + kicad-cli + real stdio MCP handshake + live KiCad IPC ping):
.\.venv\Scripts\python.exe scripts\verify_connection.py

# Offline check (without KiCad open):
.\.venv\Scripts\python.exe scripts\verify_connection.py --skip-kicad
```

On macOS/Linux:
```bash
.venv/bin/python scripts/verify_connection.py
.venv/bin/python scripts/verify_connection.py --skip-kicad
```

Expected output:
```text
[OK]   Python 3.12.x with all required packages (9/9)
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
| `KICAD_MCP_DATASHEET_DIR` | Shared global cache directory for downloaded PDF datasheets | `~/.kicad-mcp/datasheets` |
| `KICAD_PILOT_LEGACY_TOOLS` | Set to `1` to expose legacy unconsolidated tool aliases | `0` |

---

## Troubleshooting

- **Unicode / encoding crashes on Windows:** Ensure `"PYTHONUTF8": "1"` is present in your `mcp_config.json` `env` block.
- **`kicad-cli` not found (custom install drive):** Auto-discovery checks Windows Registry and `<DRIVE>:\KiCad` (`C:`, `D:`, `E:`), or pass `--kicad-cli "<PATH>\kicad-cli.exe"` / set `KICAD_CLI` in `env`.
- **KiCad IPC connection refused:** Open KiCad 9/10 PCB Editor, open a `.kicad_pcb` board, and confirm **Preferences → Plugins → ☑ Enable KiCad API** is checked. Restart KiCad after enabling it.
- **"KiCad PCB Editor is currently busy":** An interactive tool or modal dialog (like DRC or Properties) is open in KiCad. Click the canvas, press `Esc`, close the dialog, and retry.
- **Schematic write blocked (unsaved changes):** Schematic tools refuse to overwrite `.kicad_sch` while a newer KiCad `_autosave-*` or unsaved editor state is detected. Save (`Ctrl+S`) or discard edits in Schematic Editor first.

---

## Development & Tests

```bash
python -m unittest discover -s tests -v
python scripts/verify_connection.py --skip-kicad
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

## Attribution & License

Released under the [MIT License](LICENSE). See [NOTICE.md](NOTICE.md) for upstream credits (`Ssbullock/kicad-pilot` and optional `Ssbullock/KiCadRoutingTools`).
