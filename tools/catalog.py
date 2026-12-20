#!/usr/bin/env python3
"""Generate a static catalog (catalog.json and index.html) from a registry checkout. Standard library only.

usage: catalog.py [REGISTRY_DIR] [OUTPUT_DIR]       defaults: . and ./catalog
The output is deterministic (no timestamps), so it can be regenerated and diffed in CI.
"""
import html
import json
import sys
from pathlib import Path

SCOPE_TEXT = {
    "memory-safety": "memory safety only (Rust-dialect code)",
    "contracts-and-memory-safety": "contracts and memory safety (includes Rattle-dialect code with contracts)",
}


def vkey(v: str):
    core, _, pre = v.partition("+")[0].partition("-")
    nums = tuple(int(x) for x in core.split("."))
    # a release sorts after its pre-releases
    return nums + ((1,) if not pre else (0, tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split("."))))


def load(root: Path) -> list[dict]:
    pkgs = []
    for f in sorted((root / "index").glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        versions = sorted(data["versions"], key=lambda e: vkey(e["version"]), reverse=True)
        active = [e for e in versions if not e.get("yanked")]
        latest = (active or versions)[0]
        pkgs.append({"name": data["name"], "latest": latest["version"], "description": latest.get("description", ""),
                     "license": latest.get("license", ""), "repository": latest.get("repository", ""),
                     "versions": [{k: e.get(k) for k in ("version", "checksum", "proofs", "proof_scope", "toolchain", "dependencies", "yanked", "archive")}
                                  for e in versions]})
    return pkgs


def render_html(pkgs: list[dict]) -> str:
    e = html.escape
    rows = []
    for p in pkgs:
        latest = next(v for v in p["versions"] if v["version"] == p["latest"])
        proof = latest["proofs"]
        label = "unverified"
        if proof == "verified":
            label = "verify passed: " + SCOPE_TEXT.get(latest.get("proof_scope") or "", "scope not recorded")
        repo = ""
        if p["repository"].startswith("https://"):
            repo = f'<a href="{e(p["repository"], quote=True)}">source</a>'
        deps = ", ".join(f"{e(n)} {e(r)}" for n, r in sorted((latest.get("dependencies") or {}).items())) or "none"
        rows.append(f"<tr><td><b>{e(p['name'])}</b></td><td>{e(p['latest'])}</td><td>{e(p['description'])}</td>"
                    f"<td>{e(label)}</td><td>{e(deps)}</td><td>{e(p['license'])}</td><td>{repo}</td>"
                    f"<td><code>{e(latest['checksum'])}</code></td></tr>")
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Rattle community packages (unofficial)</title>"
            "<style>body{font:15px system-ui;margin:2rem}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.3rem .6rem;text-align:left;vertical-align:top}</style></head><body>"
            "<h1>Rattle community packages</h1><p><b>Unofficial and experimental.</b> Not affiliated with Anthropic. "
            "&ldquo;verify passed&rdquo; records that <code>rattle-package verify</code> succeeded on exactly that source for the publisher; for Rust-dialect code it means memory safety only. "
            "It is not an audit and not a signature.</p>"
            "<table><tr><th>Package</th><th>Latest</th><th>Description</th><th>Proofs</th><th>Dependencies</th><th>License</th><th>Source</th><th>Archive checksum</th></tr>"
            + "".join(rows) + "</table></body></html>\n")


def main(argv) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(".")
    out = Path(argv[2]) if len(argv) > 2 else Path("catalog")
    pkgs = load(root)
    out.mkdir(parents=True, exist_ok=True)
    (out / "catalog.json").write_text(json.dumps({"format": 0, "packages": pkgs}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "index.html").write_text(render_html(pkgs), encoding="utf-8")
    print(f"catalog: {len(pkgs)} package(s) written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
