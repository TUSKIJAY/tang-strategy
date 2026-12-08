#!/usr/bin/env python3
"""Publish and restore hash-pinned Tang database Release snapshots."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from . import tang_db_snapshot as storage
except ImportError:
    import tang_db_snapshot as storage

REPOSITORY = storage.REPOSITORY
MANIFEST_PATH = Path("data/sqlite/snapshot.json")
DATABASE_PATH = Path("data/sqlite/tang_strategy_live_extended.db")
KEYS = (storage.KEYS - {"source_commit_sha"}) | {"base_commit_sha", "release_id", "asset_id"}


def validate_manifest(value: dict) -> dict:
    if not isinstance(value, dict) or set(value) != KEYS or type(value.get("schema_version")) is not int or value["schema_version"] != 2:
        raise ValueError("Invalid production snapshot manifest")
    for key in ("release_id", "asset_id"):
        if type(value[key]) is not int or value[key] <= 0:
            raise ValueError("Invalid Release or asset ID")
    if value["release_tag"] != f"db-snapshot-{value['db_sha256']}":
        raise ValueError("Invalid production snapshot tag")
    storage.validate_manifest(as_trial_manifest(value))
    return value


def as_trial_manifest(value: dict) -> dict:
    result = {k: value[k] for k in storage.KEYS if k not in {"source_commit_sha", "release_tag", "schema_version"}}
    result.update(schema_version=1, source_commit_sha=value["base_commit_sha"],
                  release_tag=f"db-trial-{value['trade_date']}-{value['db_sha256']}")
    return result


def load_manifest(path: Path) -> dict:
    storage.regular_file(path)
    if path.stat().st_size > 16384:
        raise ValueError("Oversized production snapshot manifest")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate snapshot manifest key")
            result[key] = value
        return result
    return validate_manifest(json.loads(path.read_text(), object_pairs_hook=unique))


def _gh(args: list[str], *, data: dict | None = None, output: Path | None = None):
    argv = ["gh", *args]
    if data is not None:
        argv += ["--input", "-"]
    if output is None:
        result = subprocess.run(argv, input=None if data is None else json.dumps(data),
                                text=True, capture_output=True, timeout=240)
    else:
        with output.open("xb") as stream:
            result = subprocess.run(argv, stdout=stream, stderr=subprocess.PIPE, timeout=240)
        if result.returncode:
            output.unlink(missing_ok=True)
            result.stderr = result.stderr.decode(errors="replace")
    if result.returncode:
        raise ValueError(f"GitHub command failed: {str(result.stderr)[-1000:]}")
    return result.stdout if output is None else None


def _json(args: list[str], **kwargs) -> dict:
    return json.loads(_gh(args, **kwargs))


def release_by_tag(tag: str) -> dict | None:
    result = subprocess.run(["gh", "release", "view", tag, "--repo", REPOSITORY,
                             "--json", "databaseId"], text=True, capture_output=True, timeout=60)
    if result.returncode:
        if "release not found" in result.stderr.lower():
            return None
        raise ValueError(f"Release lookup failed: {result.stderr[-1000:]}")
    identity = json.loads(result.stdout).get("databaseId")
    if type(identity) is not int or identity <= 0:
        raise ValueError("Invalid Release identity")
    return _json(["api", f"repos/{REPOSITORY}/releases/{identity}"])


def verify_remote(manifest: dict, release: dict, *, allow_draft: bool = False) -> dict:
    validate_manifest(manifest)
    if (release.get("id") != manifest["release_id"] or release.get("tag_name") != manifest["release_tag"]
            or release.get("target_commitish") != manifest["base_commit_sha"]
            or release.get("prerelease") is not False
            or (not allow_draft and (release.get("draft") is not False or not release.get("published_at")))):
        raise ValueError("Release identity or published state mismatch")
    matches = [a for a in release.get("assets", []) if a.get("id") == manifest["asset_id"]]
    if len(matches) != 1:
        raise ValueError("Snapshot asset is missing or ambiguous")
    asset = matches[0]
    if (asset.get("name") != manifest["asset_name"] or asset.get("size") != manifest["archive_bytes"]
            or asset.get("state") != "uploaded"):
        raise ValueError("Snapshot asset metadata mismatch")
    digest = asset.get("digest")
    if digest is not None and digest != "sha256:" + manifest["archive_sha256"]:
        raise ValueError("Snapshot server digest mismatch")
    return asset


def download_verified(manifest: dict, directory: Path, *, allow_draft: bool = False) -> Path:
    validate_manifest(manifest)
    remote = _json(["api", f"repos/{REPOSITORY}/releases/{manifest['release_id']}"])
    verify_remote(manifest, remote, allow_draft=allow_draft)
    archive = directory / manifest["asset_name"]
    _gh(["api", "-H", "Accept: application/octet-stream",
         f"repos/{REPOSITORY}/releases/assets/{manifest['asset_id']}"], output=archive)
    if archive.stat().st_size != manifest["archive_bytes"] or storage.sha256(archive) != manifest["archive_sha256"]:
        raise ValueError("Downloaded snapshot differs from the trusted manifest")
    return archive


def verify_cache(manifest: dict, target: Path) -> None:
    validate_manifest(manifest)
    storage.regular_file(target)
    storage.no_sidecars(target)
    if target.stat().st_size != manifest["db_bytes"] or storage.sha256(target) != manifest["db_sha256"]:
        raise ValueError("Local database differs from the pinned snapshot")


def fetch(manifest: dict, target: Path) -> dict:
    validate_manifest(manifest)
    if os.path.lexists(target):
        verify_cache(manifest, target)
        return {"db_sha256": manifest["db_sha256"], "db_bytes": manifest["db_bytes"], "reused": True}
    with tempfile.TemporaryDirectory(prefix="tang-db-download-") as raw:
        archive = download_verified(manifest, Path(raw))
        result = storage.restore(as_trial_manifest(manifest), archive, target)
        return {**result, "reused": False}


def publish(source: Path, trade_date: str, base_commit: str, expected_sha256: str) -> dict:
    """Upload first, verify a real download, publish, then return the Git manifest."""
    with tempfile.TemporaryDirectory(prefix="tang-db-publish-") as raw:
        root = Path(raw)
        package = storage.pack(source, root / "package", trade_date, base_commit, expected_sha256)
        tag = f"db-snapshot-{expected_sha256}"
        remote = release_by_tag(tag)
        if remote is None:
            remote = _json(["api", "--method", "POST", f"repos/{REPOSITORY}/releases"], data={
                "tag_name": tag, "target_commitish": base_commit, "draft": True,
                "prerelease": False, "make_latest": "false", "name": f"Database snapshot {trade_date}",
                "body": f"Accepted SPY/QQQ snapshot through {trade_date}.\nDB SHA-256: {expected_sha256}\nBase code commit: {base_commit}\n",
            })
        if remote.get("tag_name") != tag or remote.get("target_commitish") != base_commit or remote.get("prerelease") is not False:
            raise ValueError("Existing Release conflicts with this snapshot")
        matches = [a for a in remote.get("assets", []) if a.get("name") == package["asset_name"]]
        if not matches:
            if remote.get("draft") is not True:
                raise ValueError("Published snapshot is missing its asset; refusing to alter it")
            _gh(["release", "upload", tag, str(root / "package" / package["asset_name"]), "--repo", REPOSITORY])
            remote = _json(["api", f"repos/{REPOSITORY}/releases/{remote['id']}"])
            matches = [a for a in remote.get("assets", []) if a.get("name") == package["asset_name"]]
        if len(matches) != 1:
            raise ValueError("Snapshot asset is ambiguous")
        manifest = {k: v for k, v in package.items() if k != "source_commit_sha"}
        manifest.update(schema_version=2, base_commit_sha=base_commit, release_tag=tag,
                        release_id=remote["id"], asset_id=matches[0]["id"])
        validate_manifest(manifest)
        verify_remote(manifest, remote, allow_draft=True)
        download = root / "download"
        download.mkdir()
        archive = download_verified(manifest, download, allow_draft=True)
        storage.restore(as_trial_manifest(manifest), archive, root / "verified.db")
        verify_cache(manifest, source)
        if remote["draft"]:
            _gh(["release", "edit", tag, "--repo", REPOSITORY, "--draft=false", "--latest=false"])
        remote = _json(["api", f"repos/{REPOSITORY}/releases/{manifest['release_id']}"])
        verify_remote(manifest, remote)
        return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("fetch", "verify"):
        command = sub.add_parser(name)
        command.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
        command.add_argument("--target", type=Path, default=DATABASE_PATH)
    command = sub.add_parser("publish")
    command.add_argument("--source", required=True, type=Path)
    command.add_argument("--trade-date", required=True)
    command.add_argument("--base-commit", required=True)
    command.add_argument("--expected-sha256", required=True)
    command.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "publish":
            if os.path.lexists(args.output):
                raise ValueError("Output manifest already exists")
            value = publish(args.source, args.trade_date, args.base_commit, args.expected_sha256)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x") as stream:
                json.dump(value, stream, indent=2, sort_keys=True)
                stream.write("\n")
            result = value
        else:
            value = load_manifest(args.manifest)
            result = fetch(value, args.target) if args.command == "fetch" else verify_cache(value, args.target)
        print(json.dumps({"ok": True, "result": result}, sort_keys=True))
        return 0
    except (ValueError, OSError, sqlite3.Error, EOFError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
