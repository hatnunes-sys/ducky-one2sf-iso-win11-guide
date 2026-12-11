# Ducky One 2 SF (DKON1967ST ISO) - Windows 11 QMK RGB Guide

Tested procedure and pre-flash safety checks for building, flashing, and controlling RGB via Python on **Windows 11** using the [Akkamir/ducky-rgb](https://github.com/Akkamir/ducky-rgb) QMK firmware (`hostrgb`).

> **WARNING / DISCLAIMER**
> Flashing third-party firmware carries a risk of bricking your keyboard. Proceed entirely at your own risk.
> - **ISO layout only** (`DKON1967ST`, Nuvoton `NUC123SD4AN0`, PDID `00012315`). Do not use on ANSI units or other hardware revisions.
> - **Factory features are lost:** Original Ducky shortcuts (`Fn+Alt+T`, macros, CM1/CM2, profiles) stop working under QMK.
> - **Do NOT press `Fn+Space`** on the QMK firmware (mapped to `QK_BOOT`, behavior on this MCU is unverified).
> - `nu-isp-cli` does not validate flash size or read back after flashing. Always run the read-only checkpoints below first.

## Tested Environment
- **Sample size:** Tested hands-on on **1 unit** (including full flash, RGB control, and revert to factory V1.12).
- **Keyboard:** Ducky One 2 SF RGB, `DKON1967ST` (ISO layout), factory firmware `DK-V1.12-220225`
- **MCU:** Nuvoton `NUC123SD4AN0` (`PDID: 00012315`)
- **OS:** Windows 11 (PowerShell 5.1) + Python 3.10+ (`hidapi`)
- **Firmware source:** [Akkamir/qmk_firmware](https://github.com/Akkamir/qmk_firmware), branch `ducky-sf-rgb-v2`, tested commit `4e45f65342ef623e65625dd26336be716a99225b`

## Prerequisites
1. Have a **second keyboard or mouse** available (the Ducky will not type while in bootloader mode).
2. Connect the keyboard **directly to a motherboard USB port** (avoid USB hubs).
3. Download the official Ducky V1.12 recovery updater (`Ducky_One2_SF_V1.12.exe`) from Ducky's official website and verify its SHA-256:
   `b58cd7dd7ee87e3962b317627baa9c7416d448c2280df0ec70b5177700998ee5`
4. Install **Python 3.10+** and `hidapi`:
   ```powershell
   pip install hidapi
   ```
5. Install Rust (`rustup`) and Microsoft C++ Build Tools, then install `nu-isp-cli` (v0.7.1, tested revision):
   ```powershell
   cargo install --git [https://github.com/elfmimi/nu-isp-rs](https://github.com/elfmimi/nu-isp-rs) --rev 9c763dd --locked nu-isp-cli
   ```

## Building the Firmware (`.bin`) on Windows 11
1. Download and install **QMK MSYS** from [msys.qmk.fm](https://msys.qmk.fm/).
2. Open the **QMK MSYS** terminal and clone the tested commit with its submodules:
   ```bash
   git clone [https://github.com/Akkamir/qmk_firmware.git](https://github.com/Akkamir/qmk_firmware.git) -b ducky-sf-rgb-v2
   cd qmk_firmware
   git checkout 4e45f65342ef623e65625dd26336be716a99225b
   git submodule update --init --recursive
   ```
3. Compile the ISO `hostrgb` firmware:
   ```bash
   make ducky/one2sf/1967st/iso:hostrgb
   ```
4. When finished, copy `ducky_one2sf_1967st_iso_hostrgb.bin` from the root of `qmk_firmware` into your working folder alongside `preflight.py`.

## Usage (`preflight.py`)

Validate a compiled firmware binary (size, core Cortex-M0 vectors, and 4-byte aligned scan for LDROM/CONFIG constants):
```powershell
python preflight.py <firmware.bin>
```

Validate the binary and verify its SHA-256 hash against your own expected value:
```powershell
python preflight.py <firmware.bin> <expected_sha256>
```
*(Note: Because different QMK MSYS compiler versions can produce slightly different binary hashes, no universal reference `.bin` SHA-256 is published here. Use `expected_sha256` to verify integrity if you compiled the binary on another machine.)*

Check the current USB mode of the keyboard (factory `0416:0123`, bootloader `0416:3F00`, or QMK `445B:07AE`):
```powershell
python preflight.py --usb
```

Require bootloader mode (exits with code `0` only if `0416:3F00` or `0416:A316` is detected):
```powershell
python preflight.py --expect-bootloader
```

## Read-Only Checkpoints (P1 to P4)
Do **not** flash until all four checkpoints pass.

1. **P1 - Validate the firmware binary**
   Checks binary size (must stay below `0xF800` / 62 KiB: 68 KB total Flash = 64 KB APROM + 4 KB LDROM, with the last 2 KB of APROM reserved for QMK wear-leveling), Cortex-M0 vectors (SP, Reset, NMI, HardFault), and a 4-byte aligned heuristic scan for LDROM/CONFIG base addresses.
   ```powershell
   python preflight.py ducky_one2sf_1967st_iso_hostrgb.bin [expected_sha256]
   ```
   All lines must return `[ OK ]` (or `[INFO]` if no reference SHA-256 is provided). If the LDROM/CONFIG check returns `[FAIL]`, **do not flash** until you inspect the `.map` file or disassembly to confirm it is not an unintended write to bootloader/config memory.

2. **P2 - Test bootloader mode**
   Unplug USB, **hold `D`**, plug USB back in, then release `D`. Run:
   ```powershell
   python preflight.py --expect-bootloader
   ```
   Must detect `0416:3F00` (or `0416:A316`) and exit with code `0`.

3. **P3 - Verify MCU ID and back up CONFIG**
   ```powershell
   nu-isp-cli info | Tee-Object -FilePath config_backup.txt
   ```
   `PDID` must be `00012315`. Save the `CONFIG` line (for example, `FFFFFF7D:000FFFFF`).

4. **P4 - Verify recovery safety net**
   While still in bootloader mode, open the official `Ducky_One2_SF_V1.12.exe` to confirm it detects the keyboard, then close it without flashing.

## Flashing
Ensure the official Ducky updater is closed, then run:
```powershell
nu-isp-cli flash ducky_one2sf_1967st_iso_hostrgb.bin
```
Wait until `SUCCESS! and launching...` appears. Do not unplug the cable during the process.

### Post-Flash Verification
1. Run `python preflight.py --usb` and confirm it shows `445B:07AE | One 2 SF ISO`.
2. Test ISO-specific keys in Notepad (for example `<`, `\`, `Ç`, `º` on a Portuguese PT Windows layout, or the equivalent ISO keys for your OS layout).
3. Re-enter bootloader (hold `D` on plug-in) and run `nu-isp-cli info` to confirm `CONFIG` is unchanged. Unplug and replug normally.

## Controlling RGB via Command Line (Windows 11)

Download both `ducky_rgb.py` and `font3x5.py` from [`Akkamir/ducky-rgb/tree/main/host`](https://github.com/Akkamir/ducky-rgb/tree/main/host) into the same folder.

### 1. Check Connection & Current State
```powershell
python ducky_rgb.py ping    # Verify HID communication (protocol v3, 68 LEDs)
python ducky_rgb.py info    # Show protocol version, LED count, and effect count
python ducky_rgb.py state   # Read current effect, HSV values, and host mode status
```

### 2. Temporary Colors (Host / PC Mode)
These commands override the keyboard LEDs immediately from Windows, without saving to flash memory.

```powershell
# Solid color across all keys (hex format)
python ducky_rgb.py solid "#0078FF"

# Color a single key or multiple keys
python ducky_rgb.py key esc "#FF0000"
python ducky_rgb.py keys wasd "#00FF00"
python ducky_rgb.py keys "esc,enter,space" "#FFFFFF"

# Horizontal gradient across the keyboard
python ducky_rgb.py gradient "#FF0000" "#0000FF"

# Turn all LEDs off
python ducky_rgb.py off

# Exit host mode and return to the keyboard's built-in firmware effects
python ducky_rgb.py effects
```

### 3. Persistent Colors & Effects (Saved to Keyboard Flash)
To keep your lighting after unplugging the keyboard or rebooting Windows, configure the base layer (`base`) and commit it with `save`.

- `--effect`: `0` to `15` (`1` is static solid color)
- `--hue`: `0` to `255` (color wheel: `0` red, `85` green, `170` blue)
- `--sat`: `0` to `255` (`0` = pure white, `255` = full color)
- `--val`: `0` to `255` (brightness)
- `--speed`: `0` to `255` (animation speed for dynamic effects)

```powershell
# Example: Set static white at brightness 200 and save to flash
python ducky_rgb.py base --effect 1 --hue 0 --sat 0 --val 200 --on
python ducky_rgb.py effects
python ducky_rgb.py save

# Example: Paint custom per-key colors on top of the base layer and save
python ducky_rgb.py paint wasd "#FF0000"
python ducky_rgb.py save

# Remove per-key custom colors and save changes to flash
python ducky_rgb.py unpaint wasd
python ducky_rgb.py clear-overlay
python ducky_rgb.py save
```

Run `python ducky_rgb.py --help` (or `python ducky_rgb.py <command> --help`) for all available options.

## Troubleshooting & Reverting to Factory Firmware

### If flashing fails or the keyboard does not enumerate
1. Unplug the keyboard completely.
2. Connect directly to a rear motherboard USB port while **holding `D`**.
3. Run `python preflight.py --expect-bootloader`. Because the Nuvoton ISP bootloader lives in protected LDROM, it should still enumerate as `0416:3F00` even if APROM is corrupted.
4. Once in bootloader mode, either retry `nu-isp-cli flash` or run the official Ducky updater below to restore factory firmware.

### Reverting to Factory Firmware
1. Unplug USB, **hold `D`**, plug USB back in, then release `D`.
2. Run the official `Ducky_One2_SF_V1.12.exe` and wait for completion.
3. Verify `python preflight.py --usb` returns `0416:0123`.

## Credits & Acknowledgments
- **QMK firmware & host protocol:** [Akkamir/ducky-rgb](https://github.com/Akkamir/ducky-rgb) (GPL-2.0)
- **Nuvoton ISP flasher:** [elfmimi/nu-isp-rs](https://github.com/elfmimi/nu-isp-rs)
- **AI Assistance:** This guide, the pre-flash safety checklist, and `preflight.py` were developed with assistance from **Claude** and **Gemini**, and verified hands-on on real hardware under Windows 11.
