# Stellaris Save Editor

Run:

```powershell
python .\stellaris_save_editor.py
```

Or double-click `run_editor.bat`.

Current features:

- Auto-detects the Stellaris save folder and Steam game folder.
- Chinese/English UI switch.
- Reads Stellaris localization and shows localized system notes beside save names.
- English search over system names, planet names, system flags, planet flags, modifiers, and deposits.
- Search results show why they matched, such as the exact planet flag or system flag.
- Edits system coordinates, star class, initializer, and system flags.
- Galaxy map mode: drag systems to move them.
- Galaxy map label modes: none, localized, English, or localized/English.
- Galaxy map panning with right/middle drag, empty-space drag, arrow keys, or WASD.
- Galaxy map hover tooltip shows system names, main star, flags, megastructures, wormholes, and native/pre-FTL hints.
- Regenerates hyperlanes for the selected system to its nearest neighbors, with reciprocal links updated.
- Shows planets inside the selected system, including planet class, size, owner/controller, flags, modifiers, and deposits.
- System objects tab: shows internal orbital rings and lets you drag planets/stars to edit their in-system `coordinate` and `orbit`.
- Performance analysis tab: read-only country table for colonies, population, fleets, and megastructures.
- Edits achievement IDs, `ironman`, and `cheated_on_save`.
- Creates a timestamped `.bak_YYYYMMDD_HHMMSS` backup before overwriting a save.
- Shows a save preview before writing changes.
- Backup manager tab can refresh, restore, and delete generated backups.

Notes:

- Hyperlane regeneration changes actual save structure. Use the automatic backup before testing in-game.
- `cheated_on_save=no` usually means no console/cheat use was recorded. Steam achievement behavior can still depend on game version, checksum, DLC, and platform state.
