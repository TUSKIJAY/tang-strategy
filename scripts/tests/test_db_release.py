from __future__ import annotations

import copy
import json
import shutil
import unittest
from unittest.mock import patch

from scripts import tang_db_release as release
from scripts.tests import test_db_snapshot


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_db_snapshot.SnapshotTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root, self.source = self.fixture.root, self.fixture.source
        package, self.archive = self.fixture.package()
        self.manifest = {k: v for k, v in package.items() if k != "source_commit_sha"}
        self.manifest.update(schema_version=2, base_commit_sha="a" * 40, release_id=1, asset_id=2,
                             release_tag="db-snapshot-" + package["db_sha256"])
        self.remote = {"id": 1, "tag_name": self.manifest["release_tag"], "target_commitish": "a" * 40,
                       "draft": False, "prerelease": False, "published_at": "2026-12-08T00:00:00Z",
                       "assets": [{"id": 2, "name": package["asset_name"], "size": package["archive_bytes"],
                                   "state": "uploaded", "digest": "sha256:" + package["archive_sha256"]}]}

    def download(self, args, *, output=None, **kwargs):
        self.assertIn("repos/TUSKIJAY/tang-strategy/releases/assets/2", args)
        shutil.copyfile(self.archive, output)

    def test_real_download_restore_and_hash_pinned_cache_reuse(self):
        target = self.root / "restored.db"
        with patch.object(release, "_json", return_value=self.remote), patch.object(release, "_gh", side_effect=self.download) as gh:
            self.assertFalse(release.fetch(self.manifest, target)["reused"])
            self.assertTrue(release.fetch(self.manifest, target)["reused"])
            gh.assert_called_once()
        self.assertEqual(target.read_bytes(), self.source.read_bytes())

    def test_metadata_confusion_and_draft_rejected(self):
        for changed in ({"id": 3}, {"tag_name": "latest"}, {"target_commitish": "b" * 40},
                        {"draft": True}, {"published_at": None}, {"prerelease": True}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                release.verify_remote(self.manifest, {**self.remote, **changed})
        for changed in ({"id": 4}, {"size": 1}, {"digest": "sha256:" + "0" * 64}, {"state": "starter"}):
            remote = copy.deepcopy(self.remote)
            remote["assets"][0].update(changed)
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                release.verify_remote(self.manifest, remote)

    def test_manifest_repository_id_and_duplicate_key_rejected(self):
        for changed in ({"repository": "other/repo"}, {"asset_id": True}, {"release_id": 0}, {"schema_version": 1}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                release.validate_manifest({**self.manifest, **changed})
        path = self.root / "duplicate.json"
        path.write_text('{"schema_version":2,"schema_version":2}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            release.load_manifest(path)

    def test_unknown_cache_is_never_replaced(self):
        target = self.root / "unknown.db"
        target.write_bytes(b"owned by another writer")
        with self.assertRaises(ValueError), patch.object(release, "_gh") as gh:
            release.fetch(self.manifest, target)
        gh.assert_not_called()
        self.assertEqual(target.read_bytes(), b"owned by another writer")

    def test_symlink_cache_is_rejected(self):
        target = self.root / "link.db"
        target.symlink_to(self.source)
        with self.assertRaises(ValueError):
            release.fetch(self.manifest, target)

    def test_published_retry_reuses_same_asset_after_real_download(self):
        with patch.object(release, "release_by_tag", return_value=self.remote), patch.object(release, "_json", return_value=self.remote), patch.object(release, "_gh", side_effect=self.download) as gh:
            value = release.publish(self.source, "2026-12-07", "a" * 40, self.manifest["db_sha256"])
            self.assertEqual(value, self.manifest)
            gh.assert_called_once()

    def test_conflicting_release_and_missing_published_asset_fail_closed(self):
        for changed in ({"target_commitish": "b" * 40}, {"assets": []}):
            with patch.object(release, "release_by_tag", return_value={**self.remote, **changed}), patch.object(release, "_gh") as gh:
                with self.assertRaises(ValueError):
                    release.publish(self.source, "2026-12-07", "a" * 40, self.manifest["db_sha256"])
                gh.assert_not_called()

    def test_corrupt_download_never_installs_database(self):
        self.archive.write_bytes(b"wrong data")
        target = self.root / "restored.db"
        with patch.object(release, "_json", return_value=self.remote), patch.object(release, "_gh", side_effect=self.download), self.assertRaises(ValueError):
            release.fetch(self.manifest, target)
        self.assertFalse(target.exists())

    def test_new_draft_upload_download_and_publish_sequence(self):
        remote = copy.deepcopy(self.remote)
        remote.update(draft=True, published_at=None, assets=[])
        events = []
        def api(args, **kwargs):
            if "POST" in args:
                events.append("create")
                self.assertIs(kwargs["data"]["draft"], True)
            return remote
        def gh(args, *, output=None, **kwargs):
            if args[:2] == ["release", "upload"]:
                events.append("upload")
                self.assertNotIn("--clobber", args)
                remote["assets"] = copy.deepcopy(self.remote["assets"])
            elif args[:2] == ["release", "edit"]:
                events.append("publish")
                self.assertIn("--latest=false", args)
                remote.update(draft=False, published_at="2026-12-08T00:00:00Z")
            else:
                events.append("download")
                self.download(args, output=output)
        with patch.object(release, "release_by_tag", return_value=None), patch.object(release, "_json", side_effect=api), patch.object(release, "_gh", side_effect=gh):
            self.assertEqual(release.publish(self.source, "2026-12-07", "a" * 40, self.manifest["db_sha256"]), self.manifest)
        self.assertEqual(events, ["create", "upload", "download", "publish"])

    def test_provenance_cli_binds_verified_database_and_manifest(self):
        import subprocess, sys
        manifest_path = self.root / "snapshot.json"
        manifest_path.write_text(json.dumps(self.manifest))
        output = self.root / "build-manifest.json"
        argv = [sys.executable, str(__import__('pathlib').Path(__file__).resolve().parents[1] / "write-build-provenance.py"),
                "--output", str(output), "--commit-sha", "a" * 40, "--built-at", "2026-12-08T00:00:00Z",
                "--snapshot-manifest", str(manifest_path), "--database", str(self.source)]
        subprocess.run(argv, check=True, capture_output=True)
        value = json.loads(output.read_text())
        self.assertEqual(value["schema_version"], 2)
        self.assertEqual(value["db_sha256"], self.manifest["db_sha256"])
        self.assertEqual(value["snapshot_sha256"], release.storage.sha256(manifest_path))
        self.source.write_bytes(b"changed")
        original = output.read_bytes()
        self.assertNotEqual(subprocess.run(argv, capture_output=True).returncode, 0)
        self.assertEqual(output.read_bytes(), original)
