from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import db


class SnapshotStartupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / 'data/sqlite/tang_strategy_live_extended.db'
        self.target.parent.mkdir(parents=True)

    def test_missing_default_database_cannot_be_created(self):
        with patch.object(db, 'REPO_DIR', self.root), self.assertRaises(RuntimeError):
            db.connect(self.target)
        self.assertFalse(self.target.exists())

    def test_missing_manifest_or_symlink_rejected_before_connect(self):
        self.target.write_bytes(b'existing')
        with patch.object(db, 'REPO_DIR', self.root), self.assertRaises(RuntimeError):
            db.connect(self.target)
        manifest = self.target.with_name('snapshot.json')
        manifest.symlink_to(self.target)
        with patch.object(db, 'REPO_DIR', self.root), self.assertRaises(RuntimeError):
            db.connect(self.target)
        self.assertEqual(self.target.read_bytes(), b'existing')

    def test_initialization_checks_hash_before_schema_writes(self):
        self.target.write_bytes(b'existing')
        self.target.with_name('snapshot.json').write_text('{}')
        with patch.object(db, 'REPO_DIR', self.root), patch.dict('sys.modules', {'tang_db_release': __import__('types').SimpleNamespace(load_manifest=lambda p: {}, verify_cache=lambda m,p: (_ for _ in ()).throw(ValueError('hash mismatch')))}), patch.object(db, 'connect') as connect, self.assertRaisesRegex(ValueError, 'hash mismatch'):
            db.init_db(self.target)
        connect.assert_not_called()
        self.assertEqual(self.target.read_bytes(), b'existing')

    def test_explicit_isolated_candidate_can_be_created(self):
        target = self.root / 'candidate.db'
        with db.connect(target) as conn:
            conn.execute('CREATE TABLE example (id INTEGER)')
        conn.close()
        self.assertTrue(target.exists())

    def test_two_management_imports_work_after_initial_snapshot_validation(self):
        import hashlib,json,sys
        from types import SimpleNamespace
        from app.services import importer
        scripts = str(Path(db.__file__).resolve().parents[2]/'scripts')
        sys.path.insert(0, scripts)
        self.addCleanup(lambda: sys.path.remove(scripts))
        db.init_target_db(self.target)
        sha = hashlib.sha256(self.target.read_bytes()).hexdigest()
        manifest = {'schema_version':2,'repository':'TUSKIJAY/tang-strategy','trade_date':'2026-12-07',
                    'base_commit_sha':'a'*40,'release_id':1,'asset_id':2,'release_tag':'db-snapshot-'+sha,
                    'asset_name':'tang-strategy-'+sha+'.db.gz','compression':'gzip','db_sha256':sha,
                    'db_bytes':self.target.stat().st_size,'archive_sha256':'b'*64,'archive_bytes':100}
        self.target.with_name('snapshot.json').write_text(json.dumps(manifest))
        strategy = self.root/'strategy.json'
        strategy.write_text('{"name":"first","version":"test"}')
        settings = SimpleNamespace(db_path=self.target)
        with patch.object(db,'REPO_DIR',self.root), patch.object(db,'settings',settings), patch.object(importer,'settings',settings):
            first = importer.import_strategy_json(strategy)
            self.assertNotEqual(hashlib.sha256(self.target.read_bytes()).hexdigest(),sha)
            strategy.write_text('{"name":"second","version":"test"}')
            self.assertEqual(importer.import_strategy_json(strategy),first)
            with db.connect() as conn:
                self.assertEqual(conn.execute('SELECT name FROM strategies WHERE id=?',(first,)).fetchone()[0],'second')
            conn.close()
            # A new process must validate the original anchor again.
            db._VERIFIED_RUNTIME_SNAPSHOTS.clear()
            with self.assertRaises(ValueError):
                db.init_db()

    def test_parent_directory_alias_cannot_skip_initial_hash_guard(self):
        import types
        self.target.write_bytes(b'existing')
        self.target.with_name('snapshot.json').write_text('{}')
        alias = self.root/'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        helper = types.SimpleNamespace(load_manifest=lambda p: {}, verify_cache=lambda m,p: (_ for _ in ()).throw(ValueError('hash mismatch')))
        with patch.object(db,'REPO_DIR',alias), patch.dict('sys.modules',{'tang_db_release':helper}), self.assertRaisesRegex(ValueError,'hash mismatch'):
            db.init_db(self.target.resolve())

    def test_symlink_database_is_rejected_even_through_resolved_alias(self):
        real = self.root/'real.db'
        real.write_bytes(b'owned data')
        self.target.symlink_to(real)
        self.target.with_name('snapshot.json').write_text('{}')
        with patch.object(db,'REPO_DIR',self.root), self.assertRaises(RuntimeError):
            db.init_db(self.target.resolve())
        self.assertEqual(real.read_bytes(),b'owned data')
