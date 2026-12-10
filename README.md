# Ducky One 2 SF (DKON1967ST ISO) - Windows 11 QMK RGB Guide

Tested procedure and pre-flash safety checks for flashing the [Akkamir/ducky-rgb](https://github.com/Akkamir/ducky-rgb) QMK firmware (`hostrgb`) and controlling RGB via Python on **Windows 11**.

> **WARNING / DISCLAIMER**
> Flashing third-party firmware carries a risk of bricking your keyboard. Proceed entirely at your own risk.
> - **ISO layout only** (`DKON1967ST`, Nuvoton `NUC123SD4AN0`, PDID `00012315`). Do not use on ANSI units or other hardware revisions.
> - **Factory features are lost:** Original Ducky shortcuts (`Fn+Alt+T`, macros, CM1/CM2, profiles) stop working under QMK.
> - **Do NOT press `Fn+Space`** on the QMK firmware (mapped to `QK_BOOT`, behavior on this MCU is unverified).
> - `nu-isp-cli` does not validate flash size or read back after flashing. Always run the read-only checkpoints below first.

## Tested Environment
- **Keyboard:** Ducky One 2 SF RGB, `DKON1967ST` (ISO layout), factory firmware `DK-V1.12-220225`
- **MCU:** Nuvoton `NUC123SD4AN0` (`PDID: 00012315`)
- **OS:** Windows 11 (PowerShell 5.1) + Python (`hidapi`)
- **Firmware source:** `Akkamir/qmk_firmware`, branch `ducky-sf-rgb-v2`, commit `4e45f65342ef623e65625dd26336be716a99225b`

## Prerequisites
1. Have a **second keyboard or mouse** available (the Ducky will not type while in bootloader mode).
2. Connect the keyboard **directly to a motherboard USB port** (avoid USB hubs).
3. Download the official Ducky V1.12 recovery updater (`Ducky_One2_SF_V1.12.exe`) from Ducky's official website and verify its SHA-256:
   `b58cd7dd7ee87e3962b317627baa9c7416d448c2280df0ec70b5177700998ee5`
4. Install Python and `hidapi`:
   ```powershell
   pip install hidapi
