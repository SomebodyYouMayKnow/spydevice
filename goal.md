# Project Goal: Visible Camera Assistant

## Goal

Build a portable, button-operated camera assistant around the **Seeed Studio XIAO ESP32-S3 Sense**. A deliberate shutter press captures a still image. A conspicuous indicator is on before and throughout each capture. The device gives a short haptic confirmation and can play a brief audio cue. Photos are saved to microSD or sent over Wi-Fi only to a destination the owner has configured.

This project is for visible, consent-based photography. It must not support hidden recording, covert transmission, or concealed signaling. Do not capture an image if the capture indicator cannot be turned on. Network delivery must be disabled until a destination and credentials are configured by the owner.

## Expected behavior

1. Power from USB or a protected single-cell LiPo.
2. Wait for an intentional press of the existing momentary button.
3. Turn on the capture indicator, capture one still, then turn the indicator off after capture is complete.
4. Give a short haptic confirmation and, when available, play a brief audio cue.
5. Save locally or deliver over Wi-Fi according to an explicitly configured mode.
6. Report camera, storage, Wi-Fi, or playback failures through a visible LED status pattern. Haptics/audio may supplement status but cannot be the only failure signal.

Photo capture, storage, playback, and network delivery require firmware. A capture indicator/status behavior is a core requirement, not an optional feature.

## Parts and sourcing

The repository includes two BOM workbooks:

- `Animal Camera + Haptics BOM.xlsx` — newer Seeed-first list.
- `Wearable Camera Assistant BOM.xlsx` — earlier sourcing and compatibility comparison.

The following are listed candidates. A listing is not evidence that a component has been purchased or that the exact breakout matches this wiring plan; inspect the received parts and workbook notes before assembly.

### Main controller

- **XIAO ESP32-S3 Sense** — ESP32-S3 controller with camera and onboard microSD support: [Seeed product page](https://www.seeedstudio.com/XIAO-ESP32S3-Sense-p-5639.html).

### Other candidate parts

- **DRV2605L haptic driver board** — [Amazon listing, ASIN B0B6CK4XLF](https://www.amazon.com/dp/B0B6CK4XLF). Confirm this exact breakout exposes motor outputs (OUT+ / OUT− or equivalent), its actual pin labels, and suitable 3.3 V I2C pull-ups.
- **3 V coin motor** — [Amazon listing, ASIN B0B4SMWM52](https://www.amazon.com/dp/B0B4SMWM52). Confirm it is a compatible two-wire ERM motor.
- **MAX98357A I2S amplifier breakout** — [Amazon listing, ASIN B0DPJRLMDJ](https://www.amazon.com/dp/B0DPJRLMDJ). Use one board from the listed two-board pack. Check the breakout's VIN range and pin labels.
- **8 Ω, 1 W mini speaker** — [Amazon listing, ASIN B0D7S8FFKY](https://www.amazon.com/dp/B0D7S8FFKY). Confirm the leads can be properly terminated at the amplifier.
- **Protected 3.7 V, 1200 mAh LiPo candidate** — EEMB LP803048, [Amazon listing, ASIN B09G2S88Q3](https://www.amazon.com/dp/B09G2S88Q3). Confirm purchase availability, protection, physical fit, connector and polarity.
- **JST-PH 2.0 mm two-pin cable candidate** — [Amazon listing, ASIN B0D4MDNZ9D](https://www.amazon.com/dp/B0D4MDNZ9D). Confirm it mates with the battery and XIAO battery pads; verify polarity before soldering.
- **microSD card up to 32 GB**, only if local storage is wanted and a suitable card is not already owned. Format FAT32.

### Already owned

Reuse the existing momentary pushbutton, LED, current-limiting resistor, and prototype/breakout board if their condition and ratings are suitable. Do not buy duplicates without a reason.

## Provisional wiring plan

This is a starting allocation, not a production schematic. Verify the exact board revision and every breakout's printed labels before connecting power. All grounds must be common.

### Battery and power

- Connect the protected single-cell LiPo to the XIAO **BAT+** and **BAT−** pads using a verified matching pigtail. Check polarity against the battery label and with a meter before soldering.
- Seeed documents USB charging for the XIAO battery connection; use the board's documented charging method and verify the actual board revision.
- DRV2605L **VCC** → XIAO **3V3**; **GND** → common ground, provided the breakout supports this supply and keeps I2C pull-ups at 3.3 V.
- MAX98357A **VIN** → a verified supply within the purchased breakout's rating; **GND** → common ground. The MAX98357A device supports 2.5–5.5 V, but the breakout implementation and battery/load behavior still need checking.
- Camera, Wi-Fi, amplifier, and motor can create simultaneous current peaks. Measure/test the combined load and watch for brownouts before finalizing the battery and supply wiring.

### Shutter and indicator

- Button terminal 1 → XIAO **D3 / GPIO4**.
- Button terminal 2 → **GND**.
- Configure the input with its internal pull-up; no external pull-up is needed for this button wiring.
- Wire the existing LED with its current-limiting resistor to an **unconflicted GPIO to be selected**. Do not assign GPIO21 without resolving the conflict: the Sense pin map also assigns GPIO21 to onboard microSD chip-select. Confirm the chosen GPIO does not collide with the actual board revision or firmware peripherals.
- Firmware must turn the indicator on before exposure. If indicator activation fails, do not capture. Use distinct visible LED patterns for ready, capture, success, and failure; haptic/audio feedback can be added.

### Haptic motor

- DRV2605L **SDA** → XIAO **D4 / GPIO5**.
- DRV2605L **SCL** → XIAO **D5 / GPIO6**.
- Driver **VCC** → **3V3** and **GND** → common ground only after confirming breakout ratings/pull-ups.
- Motor's two leads → driver **OUT+** and **OUT−**. Never connect the motor directly to an ESP32 GPIO.

### Speaker

- MAX98357A **BCLK** → **D0 / GPIO1**; **LRC/WS** → **D1 / GPIO2**; **DIN** → **D2 / GPIO3**. Match the firmware I2S configuration to this provisional mapping.
- Speaker leads → amplifier **SPK+** and **SPK−**. The output is differential; do not connect either speaker lead to ground.
- Keep audio volume moderate during power integration.

### Camera and microSD

- Attach the camera module to the Sense expansion connector and configure firmware for the exact camera sensor supplied with the board.
- The Sense camera uses dedicated expansion-board GPIOs. The onboard microSD uses GPIO21 for chip select and GPIO7/8/9 for SPI. Keep these pins reserved when using the onboard card slot.
- Seeed documents microSD cards up to 32 GB, FAT32. Enable PSRAM in the selected camera firmware configuration as required by Seeed's camera guide.

## Firmware and data requirements

- Implement button debounce and one-image-per-press behavior.
- Make the capture indicator state machine reliable: indicator on before capture, remains on throughout exposure, then off; refuse capture if the indicator cannot be activated.
- Provide an unambiguous LED status/failure pattern independent of speaker and haptic availability.
- Start with local microSD capture. Add Wi-Fi transfer only after destination setup, credential storage, delivery feedback, and failure behavior are defined. Never ship credentials in source control. The backend contract is in `backend/README.md`.
- Avoid continuous recording and automatic transmission; this is a deliberate still-photo device.

## Compatibility checks before assembly

1. Inspect both BOMs and reconcile them with parts actually owned or purchased.
2. Confirm the exact camera sensor/revision, haptic driver output pins, haptic motor type/rating, amplifier breakout voltage range, and speaker connector.
3. Confirm battery protection, connector mate, polarity, physical fit, and the board's documented charge method.
4. Select and document a capture-indicator GPIO that does not conflict with microSD or other peripherals.
5. Draw a definitive schematic/wiring diagram from the actual labels; keep battery polarity and common-ground requirements explicit.
6. Test camera + microSD + Wi-Fi + audio + haptic under combined peak load and document brownout behavior before final assembly.

## Repository layout

- `goal.md` — product behavior, current parts candidates, provisional wiring, and acceptance requirements.
- `PROJECT_ANALYSIS.md` — project status, design risks, and recommended build sequence.
- `README.md` — short entry point and links to the two BOMs.
- `Animal Camera + Haptics BOM.xlsx` — newer sourcing list.
- `Wearable Camera Assistant BOM.xlsx` — earlier sourcing/compatibility comparison.
- `firmware/` — firmware when added.
- `backend/` — image gateway, AI request handling, optional WAV speech, and deployment examples.
- `hardware/` — definitive schematic, pin map, and assembly diagrams when added.
- `docs/` — build, flash, operation, and test notes when added.

ESP32 firmware, final schematic, enclosure, and detailed assembly/operation instructions remain to be created. Backend deployment, the owner's prompt, API credentials, and the public HTTPS endpoint also remain to be configured.

## Primary references

- [Seeed XIAO ESP32-S3 Sense setup and pin map](https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/)
- [Seeed camera and microSD guide](https://wiki.seeedstudio.com/xiao_esp32s3_camera_usage/)
- [TI DRV2605L datasheet](https://www.ti.com/lit/ds/symlink/drv2605l.pdf)
- [Analog Devices MAX98357A product information](https://www.analog.com/en/products/MAX98357A.html)

