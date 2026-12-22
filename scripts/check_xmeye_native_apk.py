#!/usr/bin/env python3
"""Check the native FunSDK files actually packaged in an XMEye test APK.

This is a static check only. It cannot establish JNI stability on a real phone.
"""
import argparse
import struct
import sys
import zipfile
from pathlib import Path

ABIS = {"arm64-v8a": (2, 183), "armeabi-v7a": (1, 40)}
PAGE_16K = 16384


def inspect_elf(data, abi):
    elf_class, machine = ABIS[abi]
    if len(data) < 52 or data[:4] != b"\x7fELF" or data[4] != elf_class or data[5] != 1:
        raise ValueError("wrong ELF class, byte order, or truncated header")
    if struct.unpack_from("<H", data, 16)[0] != 3:
        raise ValueError("not an ELF shared object")
    if struct.unpack_from("<H", data, 18)[0] != machine:
        raise ValueError("wrong ELF machine")
    if elf_class == 2:
        if len(data) < 64:
            raise ValueError("truncated ELF64 header")
        phoff = struct.unpack_from("<Q", data, 32)[0]
        entsize, count = struct.unpack_from("<HH", data, 54)
        minimum = 56
    else:
        phoff = struct.unpack_from("<I", data, 28)[0]
        entsize, count = struct.unpack_from("<HH", data, 42)
        minimum = 32
    if entsize < minimum or not count or phoff + entsize * count > len(data):
        raise ValueError("invalid program header table")
    loads = []
    for i in range(count):
        pos = phoff + entsize * i
        if struct.unpack_from("<I", data, pos)[0] != 1:
            continue
        if elf_class == 2:
            offset, vaddr, _, filesz, memsz, align = struct.unpack_from("<6Q", data, pos + 8)
        else:
            offset, vaddr, _, filesz, memsz, _, align = struct.unpack_from("<7I", data, pos + 4)
        if offset + filesz > len(data) or filesz > memsz:
            raise ValueError("invalid load segment")
        loads.append(align >= PAGE_16K and offset % PAGE_16K == vaddr % PAGE_16K)
    if not loads:
        raise ValueError("no ELF load segments")
    return all(loads)


def verify(apk, aar):
    errors, warnings, details = [], [], []
    with zipfile.ZipFile(aar) as sdk, zipfile.ZipFile(apk) as app:
        for abi in ABIS:
            prefix = f"jni/{abi}/"
            expected = sorted(name[len(prefix):] for name in sdk.namelist()
                              if name.startswith(prefix) and name.endswith(".so") and "/" not in name[len(prefix):])
            if "libFunSDK.so" not in expected:
                errors.append(f"{abi}: original AAR lacks libFunSDK.so")
            for name in expected:
                entry = f"lib/{abi}/{name}"
                if app.namelist().count(entry) != 1:
                    errors.append(f"{entry}: missing or duplicated in APK")
                    continue
                try:
                    aligned = inspect_elf(app.read(entry), abi)
                    details.append(f"{entry}: ELF ABI OK, 16 KiB load segments {'OK' if aligned else 'not aligned'}")
                    if abi == "arm64-v8a" and not aligned:
                        warnings.append(f"{entry}: 16 KiB pages need device compatibility testing")
                except ValueError as exc:
                    errors.append(f"{entry}: {exc}")
    return errors, warnings, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--aar", required=True, type=Path)
    args = parser.parse_args()
    try:
        errors, warnings, details = verify(args.apk, args.aar)
    except (OSError, zipfile.BadZipFile, struct.error) as exc:
        print(f"ERROR: cannot inspect APK/AAR: {exc}", file=sys.stderr)
        return 1
    for line in details:
        print(line)
    for line in warnings:
        print(f"WARNING: {line}")
    for line in errors:
        print(f"ERROR: {line}")
    print("Static package verification only; physical camera/runtime testing still required.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
