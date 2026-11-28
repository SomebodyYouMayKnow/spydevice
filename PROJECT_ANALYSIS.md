# Project Analysis and Working Brief

## What this project is

Build a portable, button-operated camera assistant based on the Seeed Studio XIAO ESP32-S3 Sense. A deliberate shutter press captures one still image. A visible light indicates capture, a small motor gives haptic feedback, and a speaker can play a short sound or prompt. Images are saved to microSD or sent over Wi-Fi to a destination the owner has explicitly configured.

The intended use is visible, consent-based photography. Capture must be clearly indicated. Do not design hidden recording, covert transmission, or concealed signaling into the device.

## User-facing behavior

1. Run from USB or a protected single-cell LiPo.
2. Wait for an intentional momentary-button press.
3. Turn on a visible capture indicator, capture a still, and give a brief vibration confirmation.
4. Save locally or deliver over Wi-Fi, according to a deliberate owner-configured mode.
5. Play an audio cue/response when audio is available.
6. Show or signal failures for camera, storage, Wi-Fi, or audio; do not silently claim success.

The board and breakouts alone do not provide these behaviors; firmware and integration are required.

## Current parts plan

- **Controller/camera/storage:** Seeed Studio XIAO ESP32-S3 Sense, its camera module, and its onboard microSD slot.
- **Haptics:** DRV2605L driver breakout plus a separate two-wire 3 V coin ERM motor.
- **Audio:** MAX98357A I2S amplifier breakout plus one 8 Ω, 1 W mini speaker.
- **Power:** Protected 3.7 V, 1200 mAh LiPo (EEMB LP803048 candidate), mating JST-PH 2.0 mm pigtail, and USB charging through the XIAO as described in the project notes.
- **Already owned:** Momentary shutter button, LED, current-limiting resistor, and prototype/breakout board. Reuse these if suitable.
- **Optional:** FAT32 microSD up to 32 GB if a suitable card is not already owned.

The project notes identify Amazon listing candidates, not verified purchases. Confirm the actual board/module pin labels, connector mating, battery polarity, motor type, and electrical limits on received parts before wiring. The workbook BOMs should be reviewed when they are available in the workspace; they are referenced in `goal.md` but are not present in the current workspace file listing.

## Proposed electrical map (provisional)

| Function | Proposed XIAO connection | Notes |
|---|---|---|
| Shutter button | D3 / GPIO4 to button; other side to GND | Use internal pull-up; pressed reads low. |
| Haptic driver I2C | SDA D4 / GPIO5; SCL D5 / GPIO6 | Driver supply proposed at 3V3; common ground. Confirm breakout pull-ups and labels. |
| Haptic motor | Driver OUT+ / OUT− | Never connect motor directly to an MCU GPIO. Confirm the purchased breakout exposes its outputs. |
| Speaker I2S | BCLK D0 / GPIO1; WS/LRC D1 / GPIO2; DIN D2 / GPIO3 | Provisional; configure firmware to match. Keep speaker between SPK+/SPK−; neither lead goes to ground. |
| Capture indicator | Existing LED + resistor on a GPIO still to be selected | Do not blindly use GPIO21 while microSD is active: the XIAO Sense pin map also assigns GPIO21 to onboard SD chip-select. Verify LED polarity/resistor and choose an unconflicted exposed pin. |
| Camera | Sense camera connector | Uses the camera-specific pins on the Sense expansion board. |
| microSD | Sense slot | GPIO21 chip select and GPIO7/8/9 SPI (D8/D9/D10); leave reserved pins alone. FAT32, max 32 GB per Seeed guide. |
| Power/ground | LiPo to verified BAT pads; all modules share ground | Verify battery polarity with labels/meter before soldering. Avoid powering the amplifier from 3V3 unless the board’s requirements and load budget support it. |

The proposed I2S pins D0–D2 and haptic I2C pins D4–D5 are exposed XIAO pins and are not the documented Sense camera or onboard SD pins. This remains a firmware and simultaneous-operation check, not a finished schematic.

## Important constraints and risks

1. **Indicator versus SD chip select:** GPIO21 is listed as both the Sense user LED and onboard SD CS. The existing indicator wiring and simultaneous SD behavior must be resolved before final pin assignment. Prefer a separate verified GPIO for the external capture indicator; preserve the capture indicator as a product requirement.
2. **Pin map and camera revision:** Camera modules and board revisions can vary. Use the official pin map for the exact hardware received. Seeed's latest documentation describes OV5640 in current kits and legacy OV2640/OV3660 support; firmware must match the actual module.
3. **Unverified haptic listing:** Confirm the DRV2605L breakout has accessible OUT+/OUT− or equivalent and that its logic/power wiring is suitable. Confirm the motor is a compatible 3 V ERM actuator.
4. **Battery connection and protection:** Match JST mating connector and polarity. Confirm the cell protection, physical fit, charge path, and runtime expectations. Do not infer polarity from wire colors alone.
5. **Power and brownouts:** Camera, Wi-Fi transmit, audio peaks, and motor drive can coincide. The battery and wiring must support peak current. Test the combined load; consider sequencing capture, haptic, and audio if needed. Keep audio volume moderate during integration.
6. **Speaker/amplifier:** MAX98357A silicon supports 2.5–5.5 V and I2S, but breakout-board VIN limits still need checking. Its speaker output is differential; connect the speaker only across the marked outputs.
7. **Data delivery and privacy:** Decide local-only versus owner-configured Wi-Fi delivery and how credentials/destination are provisioned. Do not bake private credentials into public firmware or transmit images to an unconfigured recipient. Define clear delivery/failure feedback.
8. **Physical build:** No enclosure, final schematic, firmware, or detailed assembly guide is currently present. Make the camera, indicator, button, and speaker visible/usable in the enclosure.

## Recommended order of work

1. **Reconcile inventory:** Inspect both BOM workbooks and actual owned/purchased parts. Resolve the haptic board, motor, battery connector/polarity, speaker connection, and SD-card availability.
2. **Freeze interfaces:** Verify exact board/camera revision and assign every GPIO. Resolve GPIO21 LED/SD-CS conflict. Draw a wiring diagram with supply rails, grounds, connectors, and pin names.
3. **Bring up firmware in slices:** Verify camera still capture; verify SD save/read; verify shutter and indicator; verify haptic; verify I2S prompt; then add Wi-Fi delivery. Keep visible status/error behavior from the start.
4. **Integrate power:** Measure behavior on USB and battery. Exercise camera + Wi-Fi + haptic + speaker at realistic peak load, watch for resets/brownouts, and adjust sequencing or power design.
5. **Finish assembly and operation notes:** Prepare a visible, accessible enclosure, wiring/schematic, firmware setup/flash instructions, battery/charging notes, and a concise use/failure guide.

## Current state and next concrete task

The GitHub repository is `SomebodyYouMayKnow/spydevice` on `main`. The remote repository contains `README.md`, `goal.md`, `LICENSE`, and both BOM workbooks. In this local workspace snapshot, the workbooks and LICENSE are not present, so their contents could not be reviewed here. An image gateway backend now exists in `backend/`, but it still needs the owner's prompt, API project key, device token, HTTPS hostname, and VPS deployment. There is no ESP32 firmware, definitive schematic, enclosure, or assembly manual yet.

The next useful task is to inspect the BOM workbooks and the actual parts, then resolve the capture-indicator GPIO and exact breakout wiring before making a definitive schematic or firmware pin configuration. Start firmware validation with button/indicator and camera/microSD, then add haptics, audio, and Wi-Fi delivery in stages.

## Primary references consulted

- Seeed XIAO ESP32-S3 Sense setup and pin map: https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/
- Seeed camera and microSD guide: https://wiki.seeedstudio.com/xiao_esp32s3_camera_usage/
- TI DRV2605L datasheet: https://www.ti.com/lit/ds/symlink/drv2605l.pdf
- Analog Devices MAX98357A product information: https://www.analog.com/en/products/MAX98357A.html
- Espressif ESP32-S3 I2S documentation: https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/peripherals/i2s.html

