from __future__ import annotations

import gzip
import hashlib
from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import tang_db_snapshot as snapshot


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.db"
        with closing(sqlite3.connect(self.source)) as conn:
            conn.executescript("""
                CREATE TABLE market_days (id INTEGER PRIMARY KEY, ticker TEXT, trade_date TEXT, session_mode TEXT);
                INSERT INTO market_days VALUES (1,'SPY','2026-12-07','extended'),(2,'QQQ','2026-12-07','extended');
                CREATE TABLE bars (id INTEGER PRIMARY KEY, day_id INTEGER REFERENCES market_days(id), value REAL);
                INSERT INTO bars VALUES (1,1,123.45),(2,2,234.56);
            """)
        self.expected = snapshot.sha256(self.source)

    def package(self, name="package"):
        output = self.root / name
        manifest = snapshot.pack(self.source, output, "2026-12-07", "a" * 40, self.expected)
        return manifest, output / manifest["asset_name"]

    def test_real_sqlite_roundtrip_preserves_every_byte(self):
        manifest, archive = self.package()
        target = self.root / "restored.db"
        receipt = snapshot.restore(manifest, archive, target)
        self.assertEqual(target.read_bytes(), self.source.read_bytes())
        self.assertEqual(receipt["market_days"], {"SPY": 1, "QQQ": 1})
        self.assertEqual(snapshot.sha256(self.source), self.expected)

    def test_pack_is_deterministic_across_directory_names(self):
        first, archive1 = self.package("first-name")
        second, archive2 = self.package("different-name")
        self.assertEqual(first, second)
        self.assertEqual(archive1.read_bytes(), archive2.read_bytes())
        self.assertEqual(archive1.read_bytes()[3] & 8, 0)  # no gzip filename

    def test_rejects_archive_tampering_without_installing_target(self):
        manifest, archive = self.package()
        archive.write_bytes(archive.read_bytes()[:-1] + b"x")
        with self.assertRaisesRegex(ValueError, "Archive"):
            snapshot.restore(manifest, archive, self.root / "target.db")
        self.assertFalse((self.root / "target.db").exists())

    def test_rejects_unexpected_existing_destination(self):
        manifest, archive = self.package()
        target = self.root / "target.db"
        target.write_bytes(b"preserve me")
        with self.assertRaises(FileExistsError):
            snapshot.restore(manifest, archive, target)
        self.assertEqual(target.read_bytes(), b"preserve me")

    def test_rejects_expansion_past_manifest_and_cleans_temporary(self):
        manifest, archive = self.package()
        manifest["db_bytes"] -= 1
        with self.assertRaisesRegex(ValueError, "exceeds"):
            snapshot.restore(manifest, archive, self.root / "target.db")
        self.assertFalse((self.root / "target.db").exists())
        self.assertEqual(list(self.root.glob(".target.db.*")), [])

    def test_rejects_missing_pair_even_with_valid_hashes(self):
        manifest, archive = self.package()
        manifest["trade_date"] = "2026-12-08"
        manifest["release_tag"] = f"db-trial-2026-12-08-{self.expected}"
        with self.assertRaisesRegex(ValueError, "pair"):
            snapshot.restore(manifest, archive, self.root / "target.db")
        self.assertFalse((self.root / "target.db").exists())

    def test_rejects_manifest_confusion_and_path_traversal(self):
        original, _ = self.package()
        for changed in (
            {"asset_name": "../other.db.gz"}, {"repository": "other/repo"},
            {"db_bytes": True}, {"db_bytes": snapshot.MAX_BYTES + 1},
            {"schema_version": True}, {"extra": 1}, {"trade_date": "2026-02-30"},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                snapshot.validate_manifest({**original, **changed})
        path = self.root / "duplicate.json"
        path.write_text('{"schema_version":1,"schema_version":1}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            snapshot.load_manifest(path)

    def test_rejects_invalid_sqlite_even_with_matching_hashes(self):
        manifest, archive = self.package()
        raw = b"not a database"
        archive.write_bytes(gzip.compress(raw, mtime=0))
        digest = hashlib.sha256(raw).hexdigest()
        manifest.update(db_sha256=digest, db_bytes=len(raw), archive_sha256=snapshot.sha256(archive),
                        archive_bytes=archive.stat().st_size, asset_name=f"tang-strategy-{digest}.db.gz",
                        release_tag=f"db-trial-2026-12-07-{digest}")
        with self.assertRaisesRegex(ValueError, "header"):
            snapshot.restore(manifest, archive, self.root / "target.db")
        self.assertFalse((self.root / "target.db").exists())

    def test_rejects_source_sidecars_and_wrong_expected_hash(self):
        with self.assertRaisesRegex(ValueError, "expected"):
            snapshot.pack(self.source, self.root / "out", "2026-12-07", "a" * 40, "b" * 64)
        self.source.with_name(self.source.name + "-wal").touch()
        with self.assertRaisesRegex(ValueError, "sidecars"):
            self.package()
        self.assertFalse((self.root / "package").exists())

    def test_rejects_foreign_key_violation(self):
        with closing(sqlite3.connect(self.source)) as conn:
            conn.execute("INSERT INTO bars VALUES (3,999,1)")
            conn.commit()
        self.expected = snapshot.sha256(self.source)
        with self.assertRaisesRegex(ValueError, "foreign key"):
            self.package()
        self.assertFalse((self.root / "package").exists())

    def test_rejects_source_drift_and_cleans_package(self):
        real_copy = snapshot.shutil.copyfile
        def changing_copy(source, target):
            result = real_copy(source, target)
            with closing(sqlite3.connect(source)) as conn:
                conn.execute("UPDATE bars SET value=999 WHERE id=1")
                conn.commit()
            return result
        with patch.object(snapshot.shutil, "copyfile", side_effect=changing_copy):
            with self.assertRaisesRegex(ValueError, "drifted"):
                self.package()
        self.assertFalse((self.root / "package").exists())

    def test_destination_created_during_validation_is_preserved(self):
        manifest, archive = self.package()
        target = self.root / "target.db"
        real_validate = snapshot.validate_db
        def competing_writer(path, trade_date):
            result = real_validate(path, trade_date)
            target.write_bytes(b"other writer")
            return result
        with patch.object(snapshot, "validate_db", side_effect=competing_writer):
            with self.assertRaises(FileExistsError):
                snapshot.restore(manifest, archive, target)
        self.assertEqual(target.read_bytes(), b"other writer")
        self.assertEqual(list(self.root.glob(".target.db.*")), [])


if __name__ == "__main__":
    unittest.main()
