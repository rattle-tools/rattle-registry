#!/usr/bin/env python3
"""Validate a registry checkout: every index entry has a matching, intact archive. Standard library only.

usage: check_index.py [REGISTRY_DIR]      exit 0 = valid, 1 = problems found (listed), 2 = usage
"""
import hashlib
import json
import re
import sys
import tarfile
import tomllib
from pathlib import Path

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
NAME = re.compile(r"^[a-z][a-z0-9]*(?:[-_][a-z0-9]+)*$")
REQUIRED = ("version", "dependencies", "checksum", "archive", "proofs", "toolchain")
PROOFS = ("verified", "unverified")


def check(root: Path) -> list[str]:
    problems: list[str] = []
    index = root / "index"
    seen_archives: set[str] = set()
    if not index.is_dir():
        return [f"{root}: no index/ directory"]
    for f in sorted(index.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            problems.append(f"{f.name}: invalid JSON: {e}")
            continue
        name = data.get("name")
        if name != f.stem or not isinstance(name, str) or not NAME.match(name):
            problems.append(f"{f.name}: 'name' must equal the file name and be a valid package name")
            continue
        versions = data.get("versions", [])
        seen_versions: set[str] = set()
        for e in versions:
            where = f"{name} {e.get('version', '?')}"
            for k in REQUIRED:
                if k not in e:
                    problems.append(f"{where}: missing '{k}'")
            if any(k not in e for k in REQUIRED):
                continue
            if not SEMVER.match(e["version"]):
                problems.append(f"{where}: not a semantic version")
            if e["version"] in seen_versions:
                problems.append(f"{where}: listed twice")
            seen_versions.add(e["version"])
            if e["proofs"] not in PROOFS:
                problems.append(f"{where}: proofs must be one of {PROOFS}")
            if e["proofs"] == "verified" and e.get("proof_scope") not in ("memory-safety", "contracts-and-memory-safety"):
                problems.append(f"{where}: a verified entry needs proof_scope (memory-safety or contracts-and-memory-safety)")
            expected = f"packages/{name}-{e['version']}.rpkg.tar.gz"
            if e["archive"] != expected:
                problems.append(f"{where}: archive must be {expected}")
                continue
            seen_archives.add(expected)
            arch = root / expected
            if not arch.is_file():
                problems.append(f"{where}: archive file is missing")
                continue
            digest = "sha256:" + hashlib.sha256(arch.read_bytes()).hexdigest()
            if digest != e["checksum"]:
                problems.append(f"{where}: checksum mismatch (index {e['checksum']}, file {digest})")
                continue
            try:
                with tarfile.open(arch) as tf:
                    member = tf.extractfile(f"{name}-{e['version']}/Rattle.toml")
                    manifest = tomllib.loads(member.read().decode("utf-8")) if member else {}
                    bad = [m.name for m in tf.getmembers() if m.name.startswith("/") or ".." in Path(m.name).parts or m.issym() or m.islnk()]
                    if bad:
                        problems.append(f"{where}: unsafe archive members {bad}")
            except (KeyError, tarfile.TarError, tomllib.TOMLDecodeError) as ex:
                problems.append(f"{where}: unreadable archive or manifest ({ex})")
                continue
            pk = manifest.get("package", {})
            if pk.get("name") != name or pk.get("version") != e["version"]:
                problems.append(f"{where}: the archive's Rattle.toml says {pk.get('name')} {pk.get('version')}")
    for a in sorted((root / "packages").glob("*.rpkg.tar.gz")) if (root / "packages").is_dir() else []:
        if f"packages/{a.name}" not in seen_archives:
            problems.append(f"packages/{a.name}: not referenced by any index entry")
    return problems


def main(argv) -> int:
    if len(argv) > 2:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(argv[1] if len(argv) == 2 else ".")
    problems = check(root)
    for p in problems:
        print("problem:", p)
    print(f"{'OK' if not problems else 'FAILED'}: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
