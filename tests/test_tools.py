import hashlib
import io
import json
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import catalog  # noqa: E402
import check_index  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def make_archive(path: Path, name: str, version: str, manifest_name=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    toml = f'[package]\nname = "{manifest_name or name}"\nversion = "{version}"\n'.encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        ti = tarfile.TarInfo(f"{name}-{version}/Rattle.toml")
        ti.size = len(toml)
        tf.addfile(ti, io.BytesIO(toml))
    data = buf.getvalue()
    path.write_bytes(data)
    return "sha256:" + hashlib.sha256(data).hexdigest()


def entry(name, version, checksum, **kw):
    e = {"version": version, "dependencies": {}, "checksum": checksum, "archive": f"packages/{name}-{version}.rpkg.tar.gz",
         "proofs": "verified", "proof_scope": "memory-safety", "toolchain": "0.2.0", "description": "d", "license": "Apache-2.0",
         "repository": "https://github.com/rattle-tools/x"}
    e.update(kw)
    return e


class Tmp(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.root = Path(self._t.name)
        self.addCleanup(self._t.cleanup)

    def add(self, name, version, **kw):
        c = make_archive(self.root / "packages" / f"{name}-{version}.rpkg.tar.gz", name, version)
        f = self.root / "index" / f"{name}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(f.read_text()) if f.exists() else {"name": name, "versions": []}
        data["versions"].append(entry(name, version, c, **kw))
        f.write_text(json.dumps(data))


class CheckTests(Tmp):
    def test_valid(self):
        self.add("a", "1.0.0")
        self.add("a", "1.1.0")
        self.assertEqual(check_index.check(self.root), [])

    def test_the_real_registry_is_valid(self):
        if (REPO / "index").is_dir():
            self.assertEqual(check_index.check(REPO), [])

    def test_checksum_mismatch(self):
        self.add("a", "1.0.0")
        with open(self.root / "packages" / "a-1.0.0.rpkg.tar.gz", "ab") as f:
            f.write(b"x")
        self.assertTrue(any("checksum" in p for p in check_index.check(self.root)))

    def test_missing_and_orphan_archives(self):
        self.add("a", "1.0.0")
        (self.root / "packages" / "a-1.0.0.rpkg.tar.gz").unlink()
        self.assertTrue(any("missing" in p for p in check_index.check(self.root)))
        make_archive(self.root / "packages" / "zzz-1.0.0.rpkg.tar.gz", "zzz", "1.0.0")
        self.assertTrue(any("not referenced" in p for p in check_index.check(self.root)))

    def test_manifest_must_match_the_entry(self):
        c = make_archive(self.root / "packages" / "a-1.0.0.rpkg.tar.gz", "a", "1.0.0", manifest_name="other")
        (self.root / "index").mkdir()
        (self.root / "index" / "a.json").write_text(json.dumps({"name": "a", "versions": [entry("a", "1.0.0", c)]}))
        self.assertTrue(any("Rattle.toml says" in p for p in check_index.check(self.root)))

    def test_bad_fields(self):
        self.add("a", "1.0.0", proofs="maybe")
        self.add("a", "1.0", archive="packages/a-1.0.rpkg.tar.gz")
        self.add("a", "1.0.0")  # duplicate
        problems = " | ".join(check_index.check(self.root))
        self.assertIn("proofs must be", problems)
        self.assertIn("not a semantic version", problems)
        self.assertIn("listed twice", problems)

    def test_verified_needs_a_scope(self):
        self.add("a", "1.0.0", proof_scope=None)
        self.assertTrue(any("proof_scope" in p for p in check_index.check(self.root)))

    def test_name_must_match_file(self):
        (self.root / "index").mkdir()
        (self.root / "index" / "a.json").write_text(json.dumps({"name": "b", "versions": []}))
        self.assertTrue(any("must equal the file name" in p for p in check_index.check(self.root)))


class CatalogTests(Tmp):
    def test_latest_and_order(self):
        for v in ("1.0.0", "1.10.0", "1.2.0", "2.0.0-rc.1"):
            self.add("a", v)
        pk = catalog.load(self.root)[0]
        self.assertEqual(pk["latest"], "2.0.0-rc.1")
        self.assertEqual([v["version"] for v in pk["versions"]], ["2.0.0-rc.1", "1.10.0", "1.2.0", "1.0.0"])

    def test_yanked_is_not_latest(self):
        self.add("a", "1.0.0")
        self.add("a", "1.1.0", yanked=True)
        self.assertEqual(catalog.load(self.root)[0]["latest"], "1.0.0")

    def test_html_is_escaped_and_honest(self):
        self.add("a", "1.0.0", description="<script>alert(1)</script>", repository="javascript:alert(1)")
        self.add("b", "1.0.0", proofs="unverified", proof_scope=None)
        h = catalog.render_html(catalog.load(self.root))
        self.assertNotIn("<script>alert", h)
        self.assertIn("&lt;script&gt;", h)
        self.assertNotIn('href="javascript:', h)  # only https links become links
        self.assertIn("memory safety only", h)
        self.assertIn("unverified", h)
        self.assertIn("Unofficial and experimental", h)

    def test_deterministic(self):
        self.add("a", "1.0.0")
        self.add("b", "0.1.0")
        o1, o2 = self.root / "o1", self.root / "o2"
        catalog.main(["x", str(self.root), str(o1)])
        catalog.main(["x", str(self.root), str(o2)])
        self.assertEqual((o1 / "catalog.json").read_bytes(), (o2 / "catalog.json").read_bytes())
        self.assertEqual((o1 / "index.html").read_bytes(), (o2 / "index.html").read_bytes())


if __name__ == "__main__":
    unittest.main()
