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
        desc = KNOWN_USB.get
