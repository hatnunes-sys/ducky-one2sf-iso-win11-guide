import argparse
import hashlib
import os
import struct
import sys

MAX_APROM_SIZE = 0xF800  # 62 KiB (64 KB APROM minus 2 KB QMK wear-leveling area)
SRAM_START = 0x20000000
SRAM_END = 0x20005000

FORBIDDEN_CONSTANTS = {
    "LDROM (0x00100000)": struct.pack("<I", 0x00100000),
    "CONFIG (0x00300000)": struct.pack("<I", 0x00300000),
}

BOOTLOADER_IDS = {(0x0416, 0x3F00), (0x0416, 0xA316)}

KNOWN_USB = {
    (0x0416, 0x0123): "Ducky One 2 SF (factory firmware)",
    (0x0416, 0x3F00): "Nuvoton ISP Bootloader (ready for P3)",
    (0x0416, 0xA316): "Nuvoton ISP Bootloader alternative (ready for P3)",
    (0x445B, 0x07AE): "Ducky One 2 SF (QMK hostrgb firmware)",
}


def report(status: str, msg: str) -> bool:
    print(f"[{status}] {msg}")
    return status == " OK "


def find_aligned_constant(data: bytes, pattern: bytes) -> int:
    start = 0
    while True:
        pos = data.find(pattern, start)
        if pos == -1:
            return -1
        if pos % 4 == 0:
            return pos
        start = pos + 1


def check_usb(expect_bootloader: bool = False) -> int:
    try:
        import hid
    except ImportError:
        report("FAIL", "Module 'hid' (hidapi) not found. Install it with: pip install hidapi")
        return 1

    devices = hid.enumerate()
    found = {}

    for dev in devices:
        vid = dev.get("vendor_id", 0)
        pid = dev.get("product_id", 0)
        if vid in (0x0416, 0x445B):
            key = (vid, pid)
            if key not in found:
                found[key] = {
                    "product": dev.get("product_string") or "Unknown",
                    "interfaces": [],
                }
            found[key]["interfaces"].append(
                (dev.get("interface_number"), dev.get("usage_page"), dev.get("usage"))
            )

    if not found:
        report("FAIL", "No Ducky/Nuvoton device (0416:* or 445B:*) detected.")
        return 1

    known_found = False
    bootloader_found = False
    for (vid, pid), info in found.items():
        known = (vid, pid) in KNOWN_USB
        desc = KNOWN_USB.get((vid, pid), "Unknown Nuvoton/QMK device")
        is_boot = (vid, pid) in BOOTLOADER_IDS

        if known:
            known_found = True
        if is_boot:
            bootloader_found = True

        status = " OK " if known else "INFO"
        report(status, f"{vid:04X}:{pid:04X} | {desc} | Product: {info['product']}")
        if is_boot:
            print("       -> Bootloader mode confirmed.")

    if expect_bootloader and not bootloader_found:
        report("FAIL", "Bootloader mode (0416:3F00 or 0416:A316) not detected.")
        return 1

    if not known_found:
        report("FAIL", "Only unknown Nuvoton/QMK devices were detected.")
        return 1

    return 0


def check_binary(bin_path: str, expected_sha: str | None) -> int:
    all_ok = True

    if not os.path.isfile(bin_path):
        report("FAIL", f"File not found: {bin_path}")
        return 1

    try:
        with open(bin_path, "rb") as f:
            data = f.read()
    except OSError as e:
        report("FAIL", f"Could not read file '{bin_path}': {e}")
        return 1

    size = len(data)
    margin = MAX_APROM_SIZE - size
    size_ok = 64 <= size <= MAX_APROM_SIZE
    all_ok &= report(
        " OK " if size_ok else "FAIL",
        f"Size: {size} bytes (0x{size:04X}) | Margin to 0xF800: {margin} bytes",
    )

    actual_sha = hashlib.sha256(data).hexdigest()
    if expected_sha:
        sha_ok = actual_sha.lower() == expected_sha.strip().lower()
        all_ok &= report(" OK " if sha_ok else "FAIL", f"SHA-256: {actual_sha}")
        if not sha_ok:
            print(f"       -> Expected: {expected_sha.strip().lower()}")
    else:
        report("INFO", f"SHA-256 (not validated against reference): {actual_sha}")

    if size >= 16:
        sp, reset_vec, nmi_vec, hardfault_vec = struct.unpack_from("<IIII", data, 0)
        sp_ok = (SRAM_START < sp <= SRAM_END) and (sp % 4 == 0)
        all_ok &= report(" OK " if sp_ok else "FAIL", f"Initial SP vector (Cortex-M0): 0x{sp:08X}")

        vectors = [
            ("Reset", reset_vec),
            ("NMI", nmi_vec),
            ("HardFault", hardfault_vec),
        ]
        for vec_name, vec_val in vectors:
            addr = vec_val & ~1
            vec_ok = ((vec_val & 1) == 1) and (0 < addr < size)
            all_ok &= report(
                " OK " if vec_ok else "FAIL",
                f"{vec_name} vector (Thumb): 0x{vec_val:08X}",
            )
    else:
        all_ok &= report("FAIL", "File too small to contain core Cortex-M0 vector table.")

    for name, pattern in FORBIDDEN_CONSTANTS.items():
        pos = find_aligned_constant(data, pattern)
        const_ok = pos == -1
        detail = "absent (4-byte aligned scan)" if const_ok else f"FOUND at aligned offset 0x{pos:04X}"
        all_ok &= report(" OK " if const_ok else "FAIL", f"Forbidden constant {name}: {detail}")

    return 0 if all_ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pre-flash validation (read-only) for Ducky One 2 SF (NUC123)."
    )
    parser.add_argument("--usb", action="store_true", help="List connected Ducky/Nuvoton USB devices.")
    parser.add_argument(
        "--expect-bootloader",
        action="store_true",
        help="Require Nuvoton ISP bootloader (0416:3F00 or 0416:A316) to exit with code 0.",
    )
    parser.add_argument("bin_path", nargs="?", help="Path to the .bin file to validate.")
    parser.add_argument("expected_sha", nargs="?", help="Expected SHA-256 hash of the .bin file.")

    args = parser.parse_args()

    usb_mode = args.usb or args.expect_bootloader
    if usb_mode and (args.bin_path or args.expected_sha):
        parser.error("Cannot combine --usb/--expect-bootloader with a firmware file path.")

    if usb_mode:
        return check_usb(expect_bootloader=args.expect_bootloader)

    if not args.bin_path:
        parser.print_help()
        return 1

    return check_binary(args.bin_path, args.expected_sha)


if __name__ == "__main__":
    sys.exit(main())
