# KiCad Live MCP Operational Rules

When using the KiCad MCP server (`kicad-pilot` / `kicad-antigravity-mcp`):

1. **Non-destructive live IPC edits:** PCB tools modify the open board in KiCad RAM via the KiCad 9/10 IPC API and never overwrite `.kicad_pcb` directly on disk. Save in KiCad only after reviewing changes.
2. **Checkpoint before major refactors:** Call `checkpoint_board` before large placement, routing, or plane edits so you can inspect `diff_since_checkpoint` or revert cleanly with `rollback_board`.
3. **Protect open schematics:** Schematic tools edit `.kicad_sch` on disk. If the user has unsaved Schematic Editor changes (`*` in the title bar), ask them to save or discard first before writing.
4. **Verify after edits:** Run `run_verification` (DRC/ERC) and inspect updated board visuals (`render_board`) after completing placement, routing, or schematic changes.
5. **Respect datasheets & constraints:** Before MCU pin swaps or critical IC layout, check `get_datasheet` constraints so strapping, boot, USB, and ADC pins are protected.
