"""Create the deterministic, offline planner snapshot from release sources."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = ROOT / "provenance"
MODULES = {"SC2_Agent", "API_Tools", "sharpy", "sc2pathlib", "jsonpickle"}
FILES = {
    "config.ini", "config.py", "version.py", "sc2_runtime.py", "sc2pathlibp.py",
    "LICENSE", "NOTICE", "python-sc2/LICENSE", "jsonpickle/COPYING.txt",
    "sharpy/LICENSE", "sc2pathlib/LICENSE", "data_sc2_260901/LICENSE",
}


def include(path):
    if any(part.startswith(".") or part.endswith(".egg-info") for part in path.parts):
        return False
    if path.as_posix() in FILES:
        return True
    if path.parts[0] in MODULES or path.parts[:2] == ("python-sc2", "sc2"):
        return path.suffix in {".py", ".json"}
    return path.parts[0] == "data_sc2_260901" and path.suffix in {".json", ".md"}


def build(paths, output):
    with output.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w", format=tarfile.PAX_FORMAT) as archive:
            for path in sorted(paths):
                if not include(path):
                    continue
                source = ROOT / path
                if source.is_symlink() or not source.resolve().is_relative_to(ROOT):
                    raise ValueError(f"Unexpected source link: {path}")
                data = source.read_bytes()
                entry = tarfile.TarInfo(path.as_posix())
                entry.size = len(data)
                entry.mode = 0o644
                # TarInfo defaults to zero time, zero UID/GID and blank user/group names.
                archive.addfile(entry, io.BytesIO(data))


def check(paths, archive_path, digest):
    if hashlib.sha256(archive_path.read_bytes()).hexdigest() != digest:
        raise SystemExit("Planner snapshot hash mismatch.")
    expected = {p.as_posix(): ROOT / p for p in paths if include(p)}
    # Compare files rather than the output of a particular zlib version.
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive:
            source = expected.pop(member.name, None)
            if source is None or not member.isfile() or source.is_symlink():
                raise SystemExit(f"Unexpected snapshot entry: {member.name}")
            with archive.extractfile(member) as stream:
                if source.read_bytes() != stream.read():
                    raise SystemExit(f"Outdated snapshot entry: {member.name}")
    if expected:
        raise SystemExit(f"Missing snapshot entry: {min(expected)}")
    print("Planner snapshot matches the release sources.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without writing files")
    args = parser.parse_args()
    if not (ROOT / ".git").exists():
        raise SystemExit("Run this release tool in a Git checkout with all sources tracked.")
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    paths = {Path(name.decode("utf-8")) for name in names.split(b"\0") if name}
    if not FILES <= {p.as_posix() for p in paths}:
        raise SystemExit("Missing release files. Stage the reviewed sources first.")
    manifest = PROVENANCE / "manifest.json"
    info = json.loads(manifest.read_text(encoding="utf-8"))
    if args.check:
        return check(paths, PROVENANCE / "source.tar.gz", info["source_archive"])
    with tempfile.TemporaryDirectory(dir=PROVENANCE) as tmp:
        snapshot = Path(tmp) / "source.tar.gz"
        build(paths, snapshot)
        info["source_archive"] = hashlib.sha256(snapshot.read_bytes()).hexdigest()
        update = Path(tmp) / "manifest.json"
        update.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
        snapshot.replace(PROVENANCE / snapshot.name)
        update.replace(manifest)
    print(info["source_archive"])


if __name__ == "__main__":
    main()
