# Contributing

Thanks for contributing to **kicad-antigravity-mcp**!

## Development Workflow

1. Fork this repository and create a feature branch (`git checkout -b feat/my-change`).
2. Create a local virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt pytest
   ```
   On Windows PowerShell:
   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\pip.exe install -r requirements.txt pytest
   ```
3. Make your changes and keep commits focused and minimal.
4. Run the automated test suite and stdio MCP handshake verification:
   ```bash
   .venv/bin/python -m unittest discover -s tests -v
   .venv/bin/python scripts/verify_connection.py --skip-kicad
   ```
5. When changing PCB/schematic tools, also verify live against KiCad 9 or 10 with **Preferences -> Plugins -> Enable KiCad API** checked, and run `scripts/verify_connection.py` without `--skip-kicad`.

## Repository Rules

- **No personal paths or secrets:** Never commit local usernames, absolute machine paths, API keys, `.env` files, or board dumps from private projects.
- **Keep MCP stdio clean:** Never write logs or debug output to `stdout` in `mcp_server.py` or `tools/*.py`; always write diagnostics to `stderr`.
- **Non-destructive KiCad edits:** PCB mutations must apply over the live KiCad IPC API in memory (never overwrite `.kicad_pcb` directly on disk).
- **Licensing:** All contributions are submitted under the [MIT License](LICENSE). Preserve upstream notices in [NOTICE.md](NOTICE.md).
