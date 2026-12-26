#!/usr/bin/env bash
# Keep the published binary and its checksums intact. Test the candidate first.
set -euo pipefail
cd "$(dirname "$0")"/..
py="${K2D_PY:-python3}"
cxx="${CXX:-g++}"
if [[ "$(uname -s)-$(uname -m)" != Linux-x86_64 ]]; then
    echo 'Use K2D_NATIVE=0 for the Python pathfinder on this platform.' >&2
    exit 1
fi
tmp=$(mktemp -d native/.build.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
flags=(-O3 -std=c++17 -fPIC -shared -ffp-contract=off)
"$cxx" "${flags[@]}" native_path.cpp -o "$tmp/libexact_path.so"
"$py" -B - "$tmp" "$cxx" "${flags[@]}" <<'PY'
import hashlib
import json
from pathlib import Path
import subprocess
import sys

directory = Path(sys.argv[1])
compiler = subprocess.check_output([sys.argv[2], "--version"], text=True).splitlines()[0]
metadata = dict(
    source_sha256=hashlib.sha256(Path("native_path.cpp").read_bytes()).hexdigest(),
    binary_sha256=hashlib.sha256((directory / "libexact_path.so").read_bytes()).hexdigest(),
    compiler=compiler, flags=sys.argv[3:],
)
(directory / "build.json").write_text(json.dumps(metadata, indent=2) + "\n")
PY
"$py" -B validation/check_native.py --candidate "$tmp"
mkdir -p native/local
mv "$tmp/libexact_path.so" native/local/
mv "$tmp/build.json" native/local/
echo 'Validated local build. Run with K2D_NATIVE=local.'
