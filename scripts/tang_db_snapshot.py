#!/usr/bin/env python3
"""Explicit, offline pack/restore trial for content-addressed SQLite snapshots.

This does not publish releases or change the production data source. A manifest
must come from a trusted local checkout; downloading it alongside an untrusted
archive does not by itself establish trust.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import zlib
from datetime import date
from pathlib import Path

REPOSITORY = "TUSKIJAY/tang-strategy"
MAX_BYTES = 2 * 1024**3
CHUNK = 1024**2
KEYS = {
    "schema_version", "repository", "trade_date", "source_commit_sha",
    "release_tag", "asset_name", "compression", "db_sha256", "db_bytes",
    "archive_sha256", "archive_bytes",
}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def regular_file(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected regular file: {path.name}")


def no_sidecars(path: Path) -> None:
    if any(os.path.lexists(str(path) + suffix) for suffix in ("-wal", "-shm", "-journal")):
        raise ValueError("SQLite sidecars present; use an accepted quiescent database")


def valid_date(value: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Invalid trade date")
    date.fromisoformat(value)


def valid_hash(value: str, length: int = 64) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{" + str(length) + "}", value):
        raise ValueError("Invalid hash")


def validate_manifest(value: dict) -> dict:
    if not isinstance(value, dict) or set(value) != KEYS:
        raise ValueError("Invalid snapshot manifest fields")
    if type(value["schema_version"]) is not int or value["schema_version"] != 1:
        raise ValueError("Unsupported snapshot schema")
    if value["repository"] != REPOSITORY or value["compression"] != "gzip":
        raise ValueError("Unexpected repository or compression")
    valid_date(value["trade_date"])
    valid_hash(value["source_commit_sha"], 40)
    for key in ("db_sha256", "archive_sha256"):
        valid_hash(value[key])
    for key in ("db_bytes", "archive_bytes"):
        if type(value[key]) is not int or not 0 < value[key] <= MAX_BYTES:
            raise ValueError("Invalid or oversized snapshot length")
    digest = value["db_sha256"]
    if value["asset_name"] != f"tang-strategy-{digest}.db.gz":
        raise ValueError("Invalid content-addressed asset name")
    if value["release_tag"] != f"db-trial-{value['trade_date']}-{digest}":
        raise ValueError("Invalid trial release tag")
    return value


def load_manifest(path: Path) -> dict:
    regular_file(path)
    if path.stat().st_size > 16384:
        raise ValueError("Oversized snapshot manifest")
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate manifest key")
            result[key] = value
        return result
    return validate_manifest(json.loads(path.read_text(), object_pairs_hook=unique_keys))


def validate_db(path: Path, trade_date: str) -> dict:
    regular_file(path)
    no_sidecars(path)
    with path.open("rb") as stream:
        if stream.read(16) != b"SQLite format 3\x00":
            raise ValueError("Invalid SQLite header")
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        connection.execute("PRAGMA query_only=ON")
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("SQLite foreign key check failed")
        tickers = {row[0] for row in connection.execute(
            "SELECT ticker FROM market_days WHERE trade_date=? AND session_mode='extended'",
            (trade_date,),
        )}
        if not {"SPY", "QQQ"}.issubset(tickers):
            raise ValueError("Snapshot lacks the requested SPY/QQQ extended-session pair")
        counts = dict(connection.execute("SELECT ticker, count(*) FROM market_days GROUP BY ticker"))
        return {"integrity": "ok", "foreign_key_violations": 0, "market_days": counts}
    finally:
        connection.close()


def pack(source: Path, output: Path, trade_date: str, source_commit: str, expected_sha256: str) -> dict:
    valid_date(trade_date)
    valid_hash(source_commit, 40)
    valid_hash(expected_sha256)
    regular_file(source)
    no_sidecars(source)
    size = source.stat().st_size
    if not 0 < size <= MAX_BYTES or sha256(source) != expected_sha256:
        raise ValueError("Source DB differs from the expected accepted database")
    output.mkdir(parents=True, exist_ok=False)
    try:
        snapshot = output / "snapshot.db"
        shutil.copyfile(source, snapshot)
        if snapshot.stat().st_size != size or sha256(snapshot) != expected_sha256:
            raise ValueError("Source DB drifted during snapshot copy")
        validate_db(snapshot, trade_date)
        asset_name = f"tang-strategy-{expected_sha256}.db.gz"
        archive = output / asset_name
        with snapshot.open("rb") as inp, archive.open("xb") as raw:
            with gzip.GzipFile(filename="", mode="wb", compresslevel=6, fileobj=raw, mtime=0) as compressed:
                shutil.copyfileobj(inp, compressed, CHUNK)
            raw.flush()
            os.fsync(raw.fileno())
        no_sidecars(source)
        if sha256(source) != expected_sha256 or source.stat().st_size != size:
            raise ValueError("Source DB drifted during packaging")
        manifest = validate_manifest({
            "schema_version": 1, "repository": REPOSITORY,
            "trade_date": trade_date, "source_commit_sha": source_commit,
            "release_tag": f"db-trial-{trade_date}-{expected_sha256}",
            "asset_name": asset_name, "compression": "gzip",
            "db_sha256": expected_sha256, "db_bytes": size,
            "archive_sha256": sha256(archive), "archive_bytes": archive.stat().st_size,
        })
        (output / "snapshot.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        snapshot.unlink()
        return manifest
    except BaseException:
        shutil.rmtree(output)
        raise


def restore(manifest: dict, archive: Path, target: Path) -> dict:
    manifest = validate_manifest(manifest)
    regular_file(archive)
    if archive.stat().st_size != manifest["archive_bytes"] or sha256(archive) != manifest["archive_sha256"]:
        raise ValueError("Archive length or SHA-256 mismatch")
    if os.path.lexists(target):
        raise FileExistsError("Restore target already exists")
    no_sidecars(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    temporary = Path(temporary_name)
    try:
        digest = hashlib.sha256()
        size = 0
        with os.fdopen(descriptor, "wb") as out, gzip.open(archive, "rb") as inp:
            while True:
                block = inp.read(min(CHUNK, manifest["db_bytes"] - size + 1))
                if not block:
                    break
                size += len(block)
                if size > manifest["db_bytes"]:
                    raise ValueError("Decompressed DB exceeds manifest length")
                digest.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        if size != manifest["db_bytes"] or digest.hexdigest() != manifest["db_sha256"]:
            raise ValueError("Restored DB length or SHA-256 mismatch")
        checks = validate_db(temporary, manifest["trade_date"])
        no_sidecars(target)
        # Same-directory hard link publishes the validated file atomically and
        # fails if another process created the destination in the meantime.
        os.link(temporary, target)
        return {"db_sha256": digest.hexdigest(), "db_bytes": size, **checks}
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("pack")
    create.add_argument("--source", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--trade-date", required=True)
    create.add_argument("--source-commit", required=True)
    create.add_argument("--expected-sha256", required=True)
    recover = commands.add_parser("restore")
    recover.add_argument("--manifest", type=Path, required=True)
    recover.add_argument("--archive", type=Path, required=True)
    recover.add_argument("--target", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = (
            pack(args.source, args.output, args.trade_date, args.source_commit, args.expected_sha256)
            if args.command == "pack" else restore(load_manifest(args.manifest), args.archive, args.target)
        )
        print(json.dumps({"ok": True, **result}, sort_keys=True))
        return 0
    except (ValueError, OSError, sqlite3.Error, EOFError, zlib.error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
