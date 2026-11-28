# Project Goal: Camera, Speaker, and Haptic Assistant

## Goal

Build a portable, button-operated camera assistant around the **Seeed Studio XIAO ESP32-S3 Sense**. A deliberate button press captures a still image. The device gives a vibration confirmation and can play a short audio response through a speaker. Photos may be saved to a microSD card or sent over Wi-Fi to a recipient the owner has explicitly configured.

This is for **visible, consent-based photography**. The camera must show a clear recording/capture indicator. It is not intended for hidden recording, covert transmission, or concealed signaling.

## Expected behavior

1. Power on from a protected single-cell LiPo battery or USB.
2. Press the existing momentary button to take a still photo.
3. Turn on the existing LED during capture and provide a short haptic confirmation.
4. Save the photo to microSD, or send it over Wi-Fi to a configured destination.
5. Play a short audio prompt or response through the speaker when the firmware has audio available.
6. Fail visibly if storage, Wi-Fi, camera initialization, or audio playback is unavailable.

Audio playback, photo capture, storage, and network delivery all require firmware; the parts alone do not implement these features.

## Parts and sourcing

### Seeed Studio

- **XIAO ESP32-S3 Sense** — ESP32-S3 controller with camera and microSD support: [product page](https://www.seeedstudio.com/XIAO-ESP32S3-Sense-p-5639.html)

### Amazon

- **DRV2605L haptic motor driver board** — [ASIN B0B6CK4XLF](https://www.amazon.com/dp/B0B6CK4XLF). Verify that the purchased board exposes motor outputs marked OUT+ / OUT− (or equivalent); this listing's output pin details still need confirmation.
- **3V coin vibration motor** — [ASIN B0B4SMWM52](https://www.amazon.com/dp/B0B4SMWM52). The motor is separate from the driver board.
- **MAX98357A I2S amplifier breakout** — [ASIN B0DPJRLMDJ](https://www.amazon.com/dp/B0DPJRLMDJ). The listing is a two-board pack; this project uses one.
- **8 Ω, 1 W mini speaker pack** — [ASIN B0D7S8FFKY](https://www.amazon.com/dp/B0D7S8FFKY). Use one speaker. The speaker lead/connector may need adapting to the amplifier's speaker terminals.
- **Protected 3.7 V, 1200 mAh LiPo** — EEMB LP803048, [ASIN B09G2S88Q3](https://www.amazon.com/dp/B09G2S88Q3). Check that the Amazon offer is available and confirm the battery connector and polarity.
- **JST-PH 2.0 mm 2-pin cable set** — [ASIN B0D4MDNZ9D](https://www.amazon.com/dp/B0D4MDNZ9D). Use a mating pigtail to connect the battery to the XIAO battery pads. Confirm the connector mate and polarity before attaching it.
- **microSD card, up to 32 GB**, only if local photo storage is wanted and no card is already owned. Format it FAT32. The Sense board has the card slot.

### Already owned

Use the existing momentary pushbutton as the shutter, plus the existing LED, current-limiting resistor, and prototype/breakout board. Do not buy duplicates unless the parts on hand are unsuitable.

## Wiring plan

All grounds must be common. Verify every board's printed pin labels before wiring.

### Battery and power

- Connect the protected single-cell LiPo to the XIAO **BAT+** and **BAT−** pads with the matching JST pigtail.
- Check polarity with the battery labels and a meter before soldering. Seeed's setup guide notes that the XIAO battery connection is soldered and the board has onboard charging through USB.
- Power the DRV2605L board from XIAO **3V3** and **GND** so its I2C pull-ups remain at safe 3.3 V logic.
- Power the MAX98357A amplifier from the LiPo/battery supply or a suitable regulated supply within its board's voltage rating. Join its ground to XIAO ground. Keep speaker volume moderate to reduce battery sag and resets.

### Shutter button and capture indicator

- Button terminal 1 → XIAO **D3 / GPIO4**.
- Button terminal 2 → **GND**.
- Configure the input with the internal pull-up; no external resistor is needed for this button.
- Use the existing LED and its resistor as a visible capture indicator on a free GPIO.

### Haptic motor

- DRV2605L **SDA** → XIAO **D4 / GPIO5**.
- DRV2605L **SCL** → XIAO **D5 / GPIO6**.
- DRV2605L **VCC** → XIAO **3V3**; **GND** → common ground.
- Vibration motor's two leads → driver **OUT+** and **OUT−**.
- Do not connect the motor directly to an ESP32 GPIO. Confirm the exact Amazon driver board provides accessible motor outputs before ordering.

### Speaker

- MAX98357A **BCLK**, **LRC/WS**, and **DIN** → XIAO I2S-capable GPIOs. A starting allocation is **D0**, **D1**, and **D2** respectively; the firmware pin configuration must match.
- MAX98357A **VIN** → approved amplifier supply; **GND** → common ground.
- Speaker leads → amplifier **SPK+** and **SPK−** terminals.
- Do not connect either speaker terminal to ground; the amplifier uses a differential output.

### Camera and microSD

- Attach the camera module to the Sense expansion connector.
- Insert a microSD card (maximum 32 GB per Seeed's guide) for local storage and format it FAT32.
- Keep the camera and microSD-reserved pins free. The suggested D0–D5 peripheral allocation above avoids the documented microSD pins, but verify the selected firmware pin map.

## Repository organization

Current root files:

- `README.md` — short project introduction.
- `goal.md` — this project's behavior, parts, and wiring plan.
- `LICENSE` — repository license.
- `Animal Camera + Haptics BOM.xlsx` — newer Seeed-first parts list.
- `Wearable Camera Assistant BOM.xlsx` — earlier sourcing comparison.

Firmware and detailed assembly drawings have not been added yet. When created, keep implementation in `firmware/`, schematics and wiring diagrams in `hardware/`, and build/test notes in `docs/`.

## Compatibility checks still required

1. Confirm the exact DRV2605L Amazon board has accessible OUT+/OUT− motor connections.
2. Confirm the bought coin motor is a compatible two-wire 3 V ERM actuator.
3. Match the EEMB battery's JST plug to the cable set, and verify polarity before soldering.
4. Confirm the speaker connector can reach the MAX98357A screw terminal; use an adapter or properly terminated wire if needed.
5. Check the battery listing is actually available and use a visible capture indicator.
6. Test camera + Wi-Fi + audio + haptic together for brownouts before final assembly.


