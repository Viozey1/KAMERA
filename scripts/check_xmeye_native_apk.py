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


# Android binary XML reader for the manifest only. Inspect the packaged file, not
# the source XML, so manifest merging cannot silently defeat process isolation.
ANDROID_NS = "http://schemas.android.com/apk/res/android"
NO_INDEX = 0xFFFFFFFF
EXPECTED_COMPONENTS = {
    "XmeyePlaybackActivity": ("activity", ":funsdk_live"),
    "XmeyeMultiPlaybackActivity": ("activity", ":funsdk_multi"),
    "XmeyeFunSdkQrProvider": ("provider", ":funsdk_qr"),
}


def read_binary_manifest(data):
    def u16(pos):
        return struct.unpack_from("<H", data, pos)[0]

    def u32(pos):
        return struct.unpack_from("<I", data, pos)[0]

    def chunk(pos, end):
        if pos + 8 > end:
            raise ValueError("truncated XML chunk")
        kind, hdr, size = struct.unpack_from("<HHI", data, pos)
        if hdr < 8 or size < hdr or pos + size > end:
            raise ValueError("invalid XML chunk size")
        return kind, hdr, pos + size

    if len(data) > 8 * 1024 * 1024:
        raise ValueError("manifest exceeds inspection limit")
    kind, header, end = chunk(0, len(data))
    if kind != 3 or end != len(data):
        raise ValueError("not an Android binary XML document")

    strings, root, stack = None, None, []

    def string(index):
        if index == NO_INDEX:
            return None
        if strings is None or index >= len(strings):
            raise ValueError("bad string index")
        return strings[index]

    pos = header
    while pos < end:
        kind, hdr, stop = chunk(pos, end)
        if kind == 1:
            if strings is not None or hdr < 28:
                raise ValueError("invalid XML string pool")
            count, _, flags, start, _ = struct.unpack_from("<5I", data, pos + 8)
            if count > 100000 or pos + hdr + count * 4 > stop:
                raise ValueError("invalid XML string count")
            strings = []
            utf8 = flags & 0x100

            def length(at):
                if utf8:
                    if at >= stop:
                        raise ValueError("truncated string length")
                    n = data[at]
                    if n & 128:
                        if at + 1 >= stop:
                            raise ValueError("truncated string length")
                        return ((n & 127) << 8) | data[at + 1], at + 2
                    return n, at + 1
                if at + 2 > stop:
                    raise ValueError("truncated string length")
                n = u16(at)
                if n & 0x8000:
                    if at + 4 > stop:
                        raise ValueError("truncated string length")
                    return ((n & 0x7FFF) << 16) | u16(at + 2), at + 4
                return n, at + 2

            for i in range(count):
                at = pos + start + u32(pos + hdr + 4 * i)
                if not pos + hdr <= at < stop:
                    raise ValueError("invalid string offset")
                n, at = length(at)
                if utf8:
                    n, at = length(at)  # byte length follows UTF-16 length
                else:
                    n *= 2
                if at + n + (1 if utf8 else 2) > stop:
                    raise ValueError("truncated string")
                strings.append(data[at:at + n].decode("utf-8" if utf8 else "utf-16-le"))
        elif kind == 0x0102:
            ext = pos + hdr
            if hdr < 16 or ext + 20 > stop:
                raise ValueError("truncated element")
            name = string(u32(ext + 4))
            attr_start, attr_size, count = struct.unpack_from("<3H", data, ext + 8)
            at = ext + attr_start
            if attr_start < 20 or attr_size < 20 or at + attr_size * count > stop:
                raise ValueError("invalid element attributes")
            attrs = {}
            for i in range(count):
                off = at + i * attr_size
                namespace, key, raw = (string(u32(off + x)) for x in (0, 4, 8))
                typ, value = data[off + 15], u32(off + 16)
                if typ == 0x12:
                    decoded = bool(value)
                elif typ == 3:
                    decoded = string(value)
                else:
                    decoded = raw if raw is not None else value
                if (namespace, key) in attrs:
                    raise ValueError("duplicate element attribute")
                attrs[(namespace, key)] = decoded
            node = {"tag": name, "attrs": attrs, "children": []}
            if stack:
                stack[-1]["children"].append(node)
            elif root is None:
                root = node
            else:
                raise ValueError("multiple root elements")
            stack.append(node)
        elif kind == 0x0103:
            ext = pos + hdr
            if not stack or ext + 8 > stop or stack[-1]["tag"] != string(u32(ext + 4)):
                raise ValueError("mismatched closing element")
            stack.pop()
        pos = stop
    if stack or root is None:
        raise ValueError("incomplete XML document")
    return root


def verify_manifest_tree(root):
    errors = []
    if root["tag"] != "manifest":
        return ["missing manifest root"]
    package = root["attrs"].get((None, "package"))
    apps = [n for n in root["children"] if n["tag"] == "application"]
    if not isinstance(package, str) or not package or len(apps) != 1:
        return ["missing APK package or unique application"]
    app = apps[0]

    def attr(node, name):
        return node["attrs"].get((ANDROID_NS, name))

    def process(value):
        return value[len(package):] if isinstance(value, str) and value.startswith(package + ":") else value

    if process(attr(app, "process")) not in (None, package):
        errors.append("application default process is not main")
    targets = {suffix: [] for suffix in EXPECTED_COMPONENTS}
    reserved = {value[1] for value in EXPECTED_COMPONENTS.values()}
    main_count = 0
    for node in app["children"]:
        name = attr(node, "name")
        if not isinstance(name, str):
            continue
        suffix = name.rsplit(".", 1)[-1]
        proc = process(attr(node, "process"))
        if suffix in targets:
            targets[suffix].append(node)
        elif proc in reserved:
            errors.append(f"unexpected component in XMEye process: {name}")
        if suffix == "MainActivity":
            main_count += 1
            if node["tag"] != "activity" or proc not in (None, package):
                errors.append("MainActivity is not in the main process")
    if main_count != 1:
        errors.append("MainActivity missing or duplicated")
    for name, (tag, expected) in EXPECTED_COMPONENTS.items():
        nodes = targets[name]
        if len(nodes) != 1:
            errors.append(f"{name}: missing or duplicate component")
            continue
        node = nodes[0]
        if node["tag"] != tag or process(attr(node, "process")) != expected:
            errors.append(f"{name}: wrong component type or process")
        if attr(node, "exported") is not False:
            errors.append(f"{name}: must explicitly be non-exported")
        if any(child["tag"] == "intent-filter" for child in node["children"]):
            errors.append(f"{name}: unexpected intent filter")
        if tag == "provider" and attr(node, "authorities") != package + ".funsdkqr":
            errors.append(f"{name}: wrong provider authority")
    return errors


def verify_manifest(apk):
    with zipfile.ZipFile(apk) as app:
        if app.namelist().count("AndroidManifest.xml") != 1:
            return ["AndroidManifest.xml missing or duplicated"]
        entry = app.getinfo("AndroidManifest.xml")
        if entry.file_size > 8 * 1024 * 1024:
            return ["AndroidManifest.xml exceeds inspection limit"]
        return verify_manifest_tree(read_binary_manifest(app.read(entry)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--aar", type=Path)
    parser.add_argument("--manifest-only", action="store_true")
    args = parser.parse_args()
    try:
        if not args.manifest_only and args.aar is None:
            parser.error("--aar is required unless --manifest-only is specified")
        errors, warnings, details = ([], [], []) if args.manifest_only else verify(args.apk, args.aar)
        manifest_errors = verify_manifest(args.apk)
        errors.extend(manifest_errors)
        if not manifest_errors:
            details.append("APK manifest: three private XMEye processes verified")
    except (OSError, zipfile.BadZipFile, struct.error, ValueError) as exc:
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
