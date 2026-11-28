# Visible Camera Assistant

A portable, button-operated camera assistant built around the Seeed Studio XIAO ESP32-S3 Sense. The planned device captures a still photo on a deliberate button press, shows a conspicuous capture indicator, gives haptic feedback, and can play a short audio cue. Photos are stored locally or sent only to an owner-configured destination.

This is a visible, consent-based photography project. Hidden recording and covert transmission are out of scope.

## Project files

- [Project goal and provisional wiring](goal.md)
- [Project analysis, status, risks, and next steps](PROJECT_ANALYSIS.md)
- [Image gateway backend and device protocol](backend/README.md)
- [Animal Camera + Haptics BOM](Animal%20Camera%20%2B%20Haptics%20BOM.xlsx) — newer Seeed-first list
- [Wearable Camera Assistant BOM](Wearable%20Camera%20Assistant%20BOM.xlsx) — earlier sourcing and compatibility comparison

The BOMs are candidate purchase lists; verify actual parts and board labels before wiring. The backend code is present, while ESP32 firmware, final schematic, enclosure, and assembly instructions still need to be built. See `goal.md` for current requirements and unresolved hardware checks.

