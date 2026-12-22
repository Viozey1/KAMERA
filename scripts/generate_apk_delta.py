#!/usr/bin/env python3
"""Generate byte-exact, gzip-compressed APK deltas for recent published builds."""
import argparse
import gzip
import hashlib
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

MAGIC = b"BKDELTA1"
ANCHOR = re.compile(rb"\x7e[\x10-\x1f]")
MAX_CHUNK = 65536
MIN_CHUNK = 1024


def chunks(data):
    start = 0
    while start < len(data):
        limit = min(start + MAX_CHUNK, len(data))
        match = ANCHOR.search(data, start + MIN_CHUNK, limit)
        end = match.end() if match else limit
        yield start, data[start:end]
        start = end


def make_patch(base, target, output):
    old, new = Path(base).read_bytes(), Path(target).read_bytes()
    index = {}
    for offset, chunk in chunks(old):
        index.setdefault(chunk, offset)
    with gzip.open(output, "wb", compresslevel=6) as out:
        out.write(MAGIC + hashlib.sha256(old).digest() + hashlib.sha256(new).digest())
        out.write(struct.pack(">QQ", len(old), len(new)))
        for _, chunk in chunks(new):
            offset = index.get(chunk)
            if offset is None:
                out.write(struct.pack(">BI", 1, len(chunk)))
                out.write(chunk)
            else:
                out.write(struct.pack(">BQI", 0, offset, len(chunk)))
        out.write(b"\x02")


def github(*args):
    return subprocess.check_output(["gh", *args], text=True)


def publish_candidates(target, build, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    releases = json.loads(github("api", "repos/{owner}/{repo}/releases?per_page=20"))
    candidates = []
    for release in releases:
        tag = release["tag_name"]
        if release["draft"] or release["prerelease"] or not re.fullmatch(r"build-\d+", tag):
            continue
        version = int(tag.split("-")[1])
        name = f"Bulut-Kamera-1.5-bk-{version}.apk"
        if version < build and any(asset["name"] == name for asset in release["assets"]):
            candidates.append((version, tag, name))
    for version, tag, name in sorted(set(candidates), reverse=True)[:3]:
        patch = output_dir / f"Bulut-Kamera-delta-{version}-to-{build}.bkdelta"
        pending = patch.with_suffix(".part")
        try:
            with tempfile.TemporaryDirectory() as directory:
                github("release", "download", tag, "--pattern", name, "--dir", directory)
                make_patch(Path(directory) / name, target, pending)
            if pending.stat().st_size >= target.stat().st_size * 0.85:
                pending.unlink()
                print(f"Delta {version}: too large; full APK remains available.")
            else:
                pending.replace(patch)
                print(f"Delta {version}: {patch.stat().st_size:,} / {target.stat().st_size:,} bytes")
        except (OSError, subprocess.CalledProcessError) as error:
            print(f"Delta {version} skipped: {error}")
        finally:
            pending.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--build", type=int, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    publish_candidates(args.target, args.build, args.output_dir)
