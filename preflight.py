import argparse
import hashlib
import os
import struct
import sys

MAX_APROM_SIZE = 0xF800
SRAM_START = 0x20000000
SRAM_END = 0x20005000

FORBIDDEN_CONSTANTS = {
    "LDROM (0x00100000)": struct.pack("<I", 0x00100000),
    "CONFIG (0x00300000)": struct.pack("<I", 0x00300000),
}

KNOWN_USB = {
    (0x0416, 0x0123): "Ducky One 2 SF (firmware de fábrica)",
    (0x0416, 0x3F00): "Nuvoton ISP Bootloader (pronto para P3)",
    (0x0416, 0xA316): "Nuvoton ISP Bootloader alternativo (pronto para P3)",
    (0x445B, 0x07AE): "Ducky One 2 SF (firmware QMK hostrgb)",
}


def report(ok: bool, msg: str) -> bool:
    tag = "[ OK ]" if ok else "[FAIL]"
    print(f"{tag} {msg}")
    return ok


def check_usb() -> int:
    try:
        import hid
    except ImportError:
        report(False, "Módulo 'hid' (hidapi) não encontrado. Instala com: pip install hidapi")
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
                    "product": dev.get("product_string") or "Desconhecido",
                    "interfaces": [],
                }
            found[key]["interfaces"].append(
                (dev.get("interface_number"), dev.get("usage_page"), dev.get("usage"))
            )

    if not found:
        report(False, "Nenhum dispositivo Ducky/Nuvoton (0416:* ou 445B:*) detetado.")
        return 1

    for (vid, pid), info in found.items():
        desc = KNOWN_USB.get((vid, pid), "Dispositivo Nuvoton/QMK desconhecido")
        is_boot = (vid, pid) in ((0x0416, 0x3F00), (0x0416, 0xA316))
        report(True, f"{vid:04X}:{pid:04X} | {desc} | Produto: {info['product']}")
        if is_boot:
            print("       -> Modo bootloader confirmado.")

    return 0


def check_binary(bin_path: str, expected_sha: str | None) -> int:
    all_ok = True

    if not os.path.isfile(bin_path):
        report(False, f"Ficheiro não encontrado: {bin_path}")
        return 1

    with open(bin_path, "rb") as f:
        data = f.read()

    size = len(data)
    margin = MAX_APROM_SIZE - size
    size_ok = 64 <= size <= MAX_APROM_SIZE
    all_ok &= report(
        size_ok,
        f"Tamanho: {size} bytes (0x{size:04X}) | Folga até 0xF800: {margin} bytes",
    )

    actual_sha = hashlib.sha256(data).hexdigest()
    if expected_sha:
        sha_ok = actual_sha.lower() == expected_sha.strip().lower()
        all_ok &= report(sha_ok, f"SHA-256: {actual_sha}")
        if not sha_ok:
            print(f"       -> Esperado: {expected_sha.strip().lower()}")
    else:
        report(True, f"SHA-256 (não validado contra referência): {actual_sha}")

    if size >= 8:
        sp, reset_vec = struct.unpack_from("<II", data, 0)
        sp_ok = (SRAM_START < sp <= SRAM_END) and (sp % 4 == 0)
        all_ok &= report(sp_ok, f"Vetor SP inicial (Cortex-M0): 0x{sp:08X}")

        reset_addr = reset_vec & ~1
        reset_ok = ((reset_vec & 1) == 1) and (0 < reset_addr < size)
        all_ok &= report(reset_ok, f"Vetor Reset (Thumb): 0x{reset_vec:08X}")
    else:
        all_ok &= report(False, "Ficheiro demasiado pequeno para conter tabela de vetores.")

    for name, pattern in FORBIDDEN_CONSTANTS.items():
        pos = data.find(pattern)
        const_ok = pos == -1
        detail = "ausente" if const_ok else f"ENCONTRADA no offset 0x{pos:04X}"
        all_ok &= report(const_ok, f"Constante proibida {name}: {detail}")

    return 0 if all_ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validação pré-gravação (só leitura) para Ducky One 2 SF (NUC123)."
    )
    parser.add_argument("--usb", action="store_true", help="Lista dispositivos USB Ducky/Nuvoton ligados.")
    parser.add_argument("bin_path", nargs="?", help="Caminho para o ficheiro .bin a validar.")
    parser.add_argument("expected_sha", nargs="?", help="SHA-256 esperado do ficheiro .bin.")

    args = parser.parse_args()

    if args.usb:
        return check_usb()

    if not args.bin_path:
        parser.print_help()
        return 1

    return check_binary(args.bin_path, args.expected_sha)


if __name__ == "__main__":
    sys.exit(main())
