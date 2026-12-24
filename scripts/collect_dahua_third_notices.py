"""Collect license notices for Go dependencies actually linked into motor 3."""
import pathlib
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parents[1]
module = root / "source/bulutkamera-work/vendor/dahua-third"
lines = subprocess.check_output(
    ["go", "list", "-deps", "-f", "{{if .Module}}{{.Module.Path}}|{{.Module.Dir}}{{end}}", "./cmd/dahua-p2p"],
    cwd=module, text=True,
).splitlines()
out = []
for entry in sorted(set(lines)):
    if "|" not in entry:
        continue
    name, directory = entry.split("|", 1)
    if not directory:
        continue
    base = pathlib.Path(directory)
    files = sorted({p for pat in ("LICENSE*", "COPYING*", "NOTICE*", "PATENTS*") for p in base.glob(pat) if p.is_file()})
    if not files:
        raise SystemExit(f"Missing license notice for {name}")
    for p in files:
        out.append(f"=== {name} / {p.name} ===\n{p.read_text(errors='replace')}\n")
pathlib.Path(sys.argv[1]).write_text("\n".join(out))
