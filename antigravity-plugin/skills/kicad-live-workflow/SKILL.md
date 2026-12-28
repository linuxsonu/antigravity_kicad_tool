---
name: kicad-live-workflow
description: Use this skill when inspecting, editing, placing, routing, verifying, or exporting KiCad 9/10 schematics and PCBs through the live kicad-antigravity-mcp server.
---

# KiCad 9/10 Live MCP Workflow

Use this procedure whenever modifying a live KiCad project through the MCP server.

## 1. Inspect Context First
- PCB summary: `get_board_summary`, `get_design_rules`, `find_footprints`
- Schematic summary: `get_schematic_summary`, `find_schematic_pcb_mismatches`
- Floorplanning: Use `board_plan` before bulk placement or routing on complex boards.

## 2. Protect State With Checkpoints
- Call `checkpoint_board` before multi-step moves, autorouting, or power-plane edits.
- For schematic edits, confirm the KiCad Schematic Editor has no unsaved edits (`*` in title bar).

## 3. Execute Co-Design & Layout
- Placement: `place_parts`, `move_footprints(mode='reroute')`, `optimize_placement`, `replicate_channel`.
- Routing: Batch signal nets with `autoroute` (do **not** pass `GND` pour nets to `autoroute`), then clean up with `polish_traces` or `route_manual`. Use `manage_zones`, `stitch_ground`, and `split_power_plane` for planes.
- Schematic capture: Use `search_kicad_libraries` and `inspect_library_symbol` before `add_schematic_symbol` / `add_schematic_wires`.

## 4. Verify & Summarize
- Run `run_verification` (DRC/ERC) and `run_design_audit` (plus `analyze_stackup_and_impedance` / `audit_reference_planes` for high-speed boards).
- Use `diff_since_checkpoint` and `render_board` to verify results before replying concisely with modified refs/nets and DRC/ERC status.
- Export manufacturing deliverables with `export_jlcpcb_fab` when requested.
