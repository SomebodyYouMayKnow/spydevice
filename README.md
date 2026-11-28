# Camera Question Assistant

A portable, button-operated question assistant built around the Seeed Studio XIAO ESP32-S3 Sense. A deliberate photo with a visible capture indicator goes to an owner-controlled backend. The backend identifies the pointed MCQ or FRQ part, returns a choice index for haptic pulses or brief speech for the speaker, and remembers compact context across FRQ photos.

This is a visible, consent-based photography project. Hidden recording and covert transmission are out of scope.

## Project files

- [Project goal and provisional wiring](goal.md)
- [Project analysis, status, risks, and next steps](PROJECT_ANALYSIS.md)
- [Image gateway backend and device protocol](backend/README.md)
- [ESP32 firmware and wiring notes](firmware/README.md)
- [Animal Camera + Haptics BOM](Animal%20Camera%20%2B%20Haptics%20BOM.xlsx) — newer Seeed-first list
- [Wearable Camera Assistant BOM](Wearable%20Camera%20Assistant%20BOM.xlsx) — earlier sourcing and compatibility comparison

The BOMs are candidate purchase lists; verify actual parts and board labels before wiring. Backend and initial ESP32 firmware code are present, while deployment, hardware integration, final schematic, enclosure, and assembly instructions remain. See `goal.md` for requirements and unresolved hardware checks.

