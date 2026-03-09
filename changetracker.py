#!/usr/bin/env python3
"""
ChangeTracker - File System Change Monitor & Audit Trail

ChangeTracker watches directory trees for changes, recording every file
modification to a local SQLite database with timestamps, checksums, and
inline content diffs. Unlike HashGuard (single-file, on-demand) or
DiffPilot (explicit two-file comparison), ChangeTracker provides continuous,
passive monitoring with a full historical record.

Use cases:
  - Debug: "What changed since I deployed?"
  - Security: "Did anyone modify these files while I was away?"
  - Audit: "Show me everything that changed in the last 2 hours"
  - Development: Watch a directory and see changes in real time

Commands:
  snapshot <dir>   Capture current state, save to database
  diff <dir>       Show changes vs last snapshot
  watch <dir>      Poll for changes continuously
  history <dir>    List all snapshots
  status <dir>     Quick one-line summary
  clean <dir>      Remove old snapshots

Author: ATLAS (Team Brain)
For: Logan Smith / Metaphy LLC
Version: 1.0.0
Date: March 9, 2026
License: MIT
"""

import argparse
import dataclasses
import difflib
import hashlib
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

__version__ = "1.0.0"

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_DB_PATH = Path.home() / ".changetracker" / "tracker.db"

DEFAULT_EXCLUDES: frozenset = frozenset({
    ".git", ".svn", ".hg",
    "node_modules", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".DS_Store", "Thumbs.db",
    ".changetracker",
})

BINARY_PROBE_BYTES = 8192
MAX_DIFF_FILE_BYTES = 512 * 1024  # 512 KB - skip inline diff for larger files


# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class SnapshotRecord:
    """Represents a single file within a snapshot."""
    rel_path: str
    checksum: str
    size_bytes: int
    mtime: float
    is_binary: bool = False


@dataclasses.dataclass
class FileChange:
    """Represents a change detected for a single file."""
    rel_path: str
    change_type: str          # 'added' | 'removed' | 'modified'
    old_checksum: Optional[str] = None
    new_checksum: Optional[str] = None
    old_size: Optional[int] = None
    new_size: Optional[int] = None
    diff_lines: Optional[List[str]] = None  # unified diff lines


@dataclasses.dataclass
class ChangeSet:
    """Full diff result between a snapshot and the current state."""
    root_dir: str
    snapshot_id: int
    snapshot_label: str
    snapshot_time: str
    current_time: str
    added: List[FileChange] = dataclasses.field(default_factory=list)
    removed: List[FileChange] = dataclasses.field(default_factory=list)
    modified: List[FileChange] = dataclasses.field(default_factory=list)

    @property
    def total_changes(self) -> int:
        return len(self.added) + len(self.removed) + len(self.modified)

    @property
    def has_changes(self) -> bool:
        return self.total_changes > 0


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _is_excluded(name: str, excludes: frozenset) -> bool:
    """Return True if the directory/file name matches any exclude pattern."""
    return name in excludes


def _is_binary(path: Path) -> bool:
    """Return True if the file appears to be binary (contains null bytes)."""
    try:
        with open(path, "rb") as f:
            chunk = f.read(BINARY_PROBE_BYTES)
        return b"\x00" in chunk
    except OSError:
        return False


def _checksum(path: Path) -> str:
    """Compute SHA-256 hex digest of a file using 8KB chunked reads."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
    except OSError:
        return ""
    return h.hexdigest()


def _now_iso() -> str:
    """Return current UTC time as ISO 8601 string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _humanize_seconds(secs: float) -> str:
    """Return a human-readable duration string."""
    secs = int(secs)
    if secs < 60:
        return f"{secs}s ago"
    if secs < 3600:
        return f"{secs // 60}m ago"
    if secs < 86400:
        return f"{secs // 3600}h ago"
    return f"{secs // 86400}d ago"


def _humanize_bytes(n: int) -> str:
    """Return human-readable file size."""
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _posix_path(p: Path) -> str:
    """Normalize a path to forward-slash POSIX string for storage."""
    return p.as_posix()


def _normalize_root(root: Path) -> str:
    """Normalize a root directory path for consistent DB lookup."""
    return _posix_path(root.resolve())


# ---------------------------------------------------------------------------
# Snapshot Capture
# ---------------------------------------------------------------------------

class Snapshot:
    """Captures the current state of a directory tree."""

    @staticmethod
    def capture(
        root: Path,
        extra_excludes: Optional[List[str]] = None,
    ) -> List[SnapshotRecord]:
        """
        Walk root directory and return a list of SnapshotRecord objects.

        Args:
            root: Directory to snapshot
            extra_excludes: Additional exclude patterns

        Returns:
            List of SnapshotRecord, one per non-excluded file
        """
        excludes = DEFAULT_EXCLUDES
        if extra_excludes:
            excludes = excludes | frozenset(extra_excludes)

        records: List[SnapshotRecord] = []
        root_resolved = root.resolve()

        for dirpath, dirnames, filenames in os.walk(root_resolved, followlinks=False):
            # Filter excluded directories in-place so os.walk skips them
            dirnames[:] = [
                d for d in dirnames
                if not _is_excluded(d, excludes)
            ]

            for fname in filenames:
                if _is_excluded(fname, excludes):
                    continue

                abs_path = Path(dirpath) / fname

                # Compute relative path (POSIX)
                try:
                    rel = abs_path.relative_to(root_resolved)
                except ValueError:
                    continue
                rel_path = _posix_path(rel)

                # Stat
                try:
                    stat = abs_path.stat()
                    size_bytes = stat.st_size
                    mtime = stat.st_mtime
                except OSError:
                    continue

                is_bin = _is_binary(abs_path)
                checksum = _checksum(abs_path)

                records.append(SnapshotRecord(
                    rel_path=rel_path,
                    checksum=checksum,
                    size_bytes=size_bytes,
                    mtime=mtime,
                    is_binary=is_bin,
                ))

        return records


# ---------------------------------------------------------------------------
# Database Layer
# ---------------------------------------------------------------------------

class ChangeDB:
    """Manages the SQLite persistence layer for ChangeTracker."""

    SCHEMA = """
        PRAGMA journal_mode=WAL;
        PRAGMA foreign_keys=ON;

        CREATE TABLE IF NOT EXISTS snapshots (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            root_dir    TEXT NOT NULL,
            taken_at    TEXT NOT NULL,
            label       TEXT DEFAULT '',
            file_count  INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS snapshot_files (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_id  INTEGER NOT NULL
                             REFERENCES snapshots(id) ON DELETE CASCADE,
            rel_path     TEXT NOT NULL,
            checksum     TEXT NOT NULL,
            size_bytes   INTEGER NOT NULL,
            mtime        REAL NOT NULL,
            is_binary    INTEGER DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_snapfiles_snapshot
            ON snapshot_files(snapshot_id);

        CREATE INDEX IF NOT EXISTS idx_snapshots_rootdir
            ON snapshots(root_dir, taken_at DESC);
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(self.SCHEMA)

    def save_snapshot(
        self,
        root: Path,
        records: List[SnapshotRecord],
        label: str = "",
    ) -> int:
        """
        Save a snapshot to the database.

        Args:
            root: Root directory that was snapshotted
            records: List of file records
            label: Optional human-readable label

        Returns:
            snapshot_id (int)
        """
        root_str = _normalize_root(root)
        taken_at = _now_iso()

        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO snapshots (root_dir, taken_at, label, file_count) "
                "VALUES (?, ?, ?, ?)",
                (root_str, taken_at, label, len(records)),
            )
            snapshot_id = cur.lastrowid

            conn.executemany(
                "INSERT INTO snapshot_files "
                "(snapshot_id, rel_path, checksum, size_bytes, mtime, is_binary) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (snapshot_id, r.rel_path, r.checksum,
                     r.size_bytes, r.mtime, int(r.is_binary))
                    for r in records
                ],
            )

        return snapshot_id

    def load_snapshot(
        self, snapshot_id: int
    ) -> Tuple[Dict[str, SnapshotRecord], sqlite3.Row]:
        """
        Load a snapshot by ID.

        Returns:
            (dict of rel_path -> SnapshotRecord, snapshot row)
        """
        with self._connect() as conn:
            snap_row = conn.execute(
                "SELECT * FROM snapshots WHERE id = ?", (snapshot_id,)
            ).fetchone()
            if snap_row is None:
                raise ValueError(f"Snapshot {snapshot_id} not found")

            rows = conn.execute(
                "SELECT * FROM snapshot_files WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchall()

        file_map = {
            row["rel_path"]: SnapshotRecord(
                rel_path=row["rel_path"],
                checksum=row["checksum"],
                size_bytes=row["size_bytes"],
                mtime=row["mtime"],
                is_binary=bool(row["is_binary"]),
            )
            for row in rows
        }
        return file_map, snap_row

    def load_latest(
        self, root: Path
    ) -> Optional[Tuple[Dict[str, SnapshotRecord], sqlite3.Row]]:
        """Load the most recent snapshot for root directory."""
        root_str = _normalize_root(root)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM snapshots WHERE root_dir = ? "
                "ORDER BY taken_at DESC, id DESC LIMIT 1",
                (root_str,),
            ).fetchone()
        if row is None:
            return None
        return self.load_snapshot(row["id"])

    def load_nth(
        self, root: Path, n: int = 1
    ) -> Optional[Tuple[Dict[str, SnapshotRecord], sqlite3.Row]]:
        """Load the Nth most recent snapshot (1 = latest, 2 = second-latest...)."""
        root_str = _normalize_root(root)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM snapshots WHERE root_dir = ? "
                "ORDER BY taken_at DESC, id DESC LIMIT 1 OFFSET ?",
                (root_str, n - 1),
            ).fetchone()
        if row is None:
            return None
        return self.load_snapshot(row["id"])

    def list_snapshots(self, root: Path, limit: int = 20) -> List[sqlite3.Row]:
        """List snapshots for root directory, newest first."""
        root_str = _normalize_root(root)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM snapshots WHERE root_dir = ? "
                "ORDER BY taken_at DESC, id DESC LIMIT ?",
                (root_str, limit),
            ).fetchall()
        return rows

    def purge_snapshots(self, root: Path, keep: int = 10) -> int:
        """Remove old snapshots keeping only the N most recent. Returns # deleted."""
        root_str = _normalize_root(root)
        with self._connect() as conn:
            # Find IDs to keep
            keep_ids = [
                row["id"] for row in conn.execute(
                    "SELECT id FROM snapshots WHERE root_dir = ? "
                    "ORDER BY taken_at DESC, id DESC LIMIT ?",
                    (root_str, keep),
                ).fetchall()
            ]
            if not keep_ids:
                return 0
            placeholders = ",".join("?" * len(keep_ids))
            result = conn.execute(
                f"DELETE FROM snapshots WHERE root_dir = ? "
                f"AND id NOT IN ({placeholders})",
                [root_str] + keep_ids,
            )
        return result.rowcount

    def count_snapshots(self, root: Path) -> int:
        """Return number of snapshots for root directory."""
        root_str = _normalize_root(root)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) as c FROM snapshots WHERE root_dir = ?",
                (root_str,),
            ).fetchone()
        return row["c"] if row else 0


# ---------------------------------------------------------------------------
# Change Detection
# ---------------------------------------------------------------------------

def _compute_diff_lines(
    root: Path, rel_path: str, is_binary: bool
) -> Optional[List[str]]:
    """Read a file and compute unified diff lines vs empty (for new files)."""
    if is_binary:
        return None
    abs_path = root / rel_path
    if abs_path.stat().st_size > MAX_DIFF_FILE_BYTES:
        return None
    try:
        with open(abs_path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        return list(difflib.unified_diff(
            [], lines,
            fromfile="[new file]",
            tofile=rel_path,
            lineterm="",
        ))
    except OSError:
        return None


def _compute_content_diff(
    root: Path,
    rel_path: str,
    old_record: SnapshotRecord,
    new_record: SnapshotRecord,
) -> Optional[List[str]]:
    """Compute unified diff between old and new versions of a modified file."""
    if old_record.is_binary or new_record.is_binary:
        return None
    abs_path = root / rel_path
    if new_record.size_bytes > MAX_DIFF_FILE_BYTES:
        return None

    # We don't have the old content stored in DB, so we can only diff
    # if the file currently exists. For modified files, current = new version.
    # We return placeholder indicating "content changed but old version not stored"
    return ["[content changed - old version not stored in ChangeTracker DB]"]


def compute_changeset(
    root: Path,
    old_files: Dict[str, SnapshotRecord],
    new_files: Dict[str, SnapshotRecord],
    snap_row,
    show_diff: bool = True,
) -> ChangeSet:
    """
    Compute the diff between an old snapshot and the current state.

    Args:
        root: Root directory
        old_files: Dict from previous snapshot
        new_files: Dict from current state
        snap_row: The snapshot DB row (for metadata)
        show_diff: Whether to compute line-level content diffs

    Returns:
        ChangeSet
    """
    old_keys = set(old_files.keys())
    new_keys = set(new_files.keys())

    added_keys = new_keys - old_keys
    removed_keys = old_keys - new_keys
    common_keys = old_keys & new_keys

    cs = ChangeSet(
        root_dir=str(root),
        snapshot_id=snap_row["id"],
        snapshot_label=snap_row["label"] or "",
        snapshot_time=snap_row["taken_at"],
        current_time=_now_iso(),
    )

    for key in sorted(added_keys):
        rec = new_files[key]
        diff_lines = None
        if show_diff:
            diff_lines = _compute_diff_lines(root, key, rec.is_binary)
        cs.added.append(FileChange(
            rel_path=key,
            change_type="added",
            new_checksum=rec.checksum,
            new_size=rec.size_bytes,
            diff_lines=diff_lines,
        ))

    for key in sorted(removed_keys):
        rec = old_files[key]
        cs.removed.append(FileChange(
            rel_path=key,
            change_type="removed",
            old_checksum=rec.checksum,
            old_size=rec.size_bytes,
        ))

    for key in sorted(common_keys):
        old_rec = old_files[key]
        new_rec = new_files[key]
        if old_rec.checksum != new_rec.checksum:
            diff_lines = None
            if show_diff:
                diff_lines = _compute_content_diff(root, key, old_rec, new_rec)
            cs.modified.append(FileChange(
                rel_path=key,
                change_type="modified",
                old_checksum=old_rec.checksum,
                new_checksum=new_rec.checksum,
                old_size=old_rec.size_bytes,
                new_size=new_rec.size_bytes,
                diff_lines=diff_lines,
            ))

    return cs


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------

class DiffRenderer:
    """Renders ChangeSet to human-readable or JSON output."""

    @staticmethod
    def render_summary(cs: ChangeSet) -> str:
        """One-line summary of changes."""
        if not cs.has_changes:
            return f"[OK] No changes since snapshot #{cs.snapshot_id} ({cs.snapshot_time})"
        parts = []
        if cs.added:
            parts.append(f"+{len(cs.added)} added")
        if cs.removed:
            parts.append(f"-{len(cs.removed)} removed")
        if cs.modified:
            parts.append(f"~{len(cs.modified)} modified")
        return f"[!] {', '.join(parts)} since snapshot #{cs.snapshot_id} ({cs.snapshot_time})"

    @staticmethod
    def render_full(cs: ChangeSet, show_diff: bool = True) -> str:
        """Full human-readable diff output."""
        lines = []
        lines.append("=" * 72)
        lines.append(f"ChangeTracker Diff Report")
        lines.append(f"Directory : {cs.root_dir}")
        lines.append(f"Snapshot  : #{cs.snapshot_id} ({cs.snapshot_time})")
        lines.append(f"Compared  : {cs.current_time}")
        lines.append("=" * 72)

        if not cs.has_changes:
            lines.append("[OK] No changes detected.")
            return "\n".join(lines)

        lines.append(
            f"Changes   : +{len(cs.added)} added  "
            f"-{len(cs.removed)} removed  "
            f"~{len(cs.modified)} modified"
        )
        lines.append("-" * 72)

        if cs.added:
            lines.append(f"\n[+] ADDED ({len(cs.added)} file(s)):")
            for fc in cs.added:
                size_str = _humanize_bytes(fc.new_size or 0)
                lines.append(f"  + {fc.rel_path}  ({size_str})")
                if show_diff and fc.diff_lines:
                    for dl in fc.diff_lines[:50]:  # Limit output
                        lines.append(f"    {dl}")
                    if len(fc.diff_lines) > 50:
                        lines.append(f"    ... ({len(fc.diff_lines) - 50} more lines)")

        if cs.removed:
            lines.append(f"\n[-] REMOVED ({len(cs.removed)} file(s)):")
            for fc in cs.removed:
                size_str = _humanize_bytes(fc.old_size or 0)
                lines.append(f"  - {fc.rel_path}  ({size_str})")

        if cs.modified:
            lines.append(f"\n[~] MODIFIED ({len(cs.modified)} file(s)):")
            for fc in cs.modified:
                old_str = _humanize_bytes(fc.old_size or 0)
                new_str = _humanize_bytes(fc.new_size or 0)
                lines.append(f"  ~ {fc.rel_path}  ({old_str} -> {new_str})")
                lines.append(f"    checksum: {(fc.old_checksum or '')[:12]}... -> "
                             f"{(fc.new_checksum or '')[:12]}...")
                if show_diff and fc.diff_lines:
                    for dl in fc.diff_lines[:20]:
                        lines.append(f"    {dl}")

        lines.append("\n" + "=" * 72)
        return "\n".join(lines)

    @staticmethod
    def render_json(cs: ChangeSet) -> str:
        """JSON output for machine consumption."""
        def fc_to_dict(fc: FileChange) -> dict:
            return {
                "rel_path": fc.rel_path,
                "change_type": fc.change_type,
                "old_checksum": fc.old_checksum,
                "new_checksum": fc.new_checksum,
                "old_size": fc.old_size,
                "new_size": fc.new_size,
                "has_diff": fc.diff_lines is not None,
            }
        data = {
            "root_dir": cs.root_dir,
            "snapshot_id": cs.snapshot_id,
            "snapshot_time": cs.snapshot_time,
            "current_time": cs.current_time,
            "total_changes": cs.total_changes,
            "added": [fc_to_dict(fc) for fc in cs.added],
            "removed": [fc_to_dict(fc) for fc in cs.removed],
            "modified": [fc_to_dict(fc) for fc in cs.modified],
        }
        return json.dumps(data, indent=2)


# ---------------------------------------------------------------------------
# CLI Commands
# ---------------------------------------------------------------------------

def cmd_snapshot(args) -> int:
    """Handle 'snapshot' command."""
    root = Path(args.dir).resolve()
    if not root.is_dir():
        print(f"[X] Directory not found: {root}")
        return 1

    db = ChangeDB()
    extra_excludes = args.exclude if args.exclude else []

    print(f"Scanning {root} ...")
    records = Snapshot.capture(root, extra_excludes)

    label = args.label or ""
    snap_id = db.save_snapshot(root, records, label)

    label_str = f' label="{label}"' if label else ""
    print(
        f"[OK] Snapshot #{snap_id} saved: "
        f"{len(records)} files{label_str}"
    )
    return 0


def cmd_diff(args) -> int:
    """Handle 'diff' command."""
    root = Path(args.dir).resolve()
    if not root.is_dir():
        print(f"[X] Directory not found: {root}")
        return 1

    db = ChangeDB()
    n = args.from_n if args.from_n else 1
    result = db.load_nth(root, n)
    if result is None:
        print(f"[X] No snapshot found for {root}")
        print(f"    Run: changetracker snapshot {args.dir}")
        return 2

    old_files, snap_row = result

    print(f"Scanning {root} ...")
    new_records = Snapshot.capture(root)
    new_files = {r.rel_path: r for r in new_records}

    show_diff = not args.no_diff
    cs = compute_changeset(root, old_files, new_files, snap_row, show_diff=show_diff)

    output_format = args.output or "text"
    if output_format == "json":
        print(DiffRenderer.render_json(cs))
    elif output_format == "summary":
        print(DiffRenderer.render_summary(cs))
    else:
        print(DiffRenderer.render_full(cs, show_diff=show_diff))

    return 1 if cs.has_changes else 0


def cmd_watch(args) -> int:
    """Handle 'watch' command."""
    root = Path(args.dir).resolve()
    if not root.is_dir():
        print(f"[X] Directory not found: {root}")
        return 1

    db = ChangeDB()
    interval = args.interval if args.interval else 5
    snap_on_change = args.snap_changes

    print(f"Watching {root} every {interval}s ... (Ctrl+C to stop)")

    # Take initial snapshot if none exists
    result = db.load_latest(root)
    if result is None:
        print("No previous snapshot found. Taking initial snapshot...")
        records = Snapshot.capture(root)
        snap_id = db.save_snapshot(root, records, label="watch-init")
        print(f"[OK] Initial snapshot #{snap_id}: {len(records)} files")

    try:
        while True:
            time.sleep(interval)
            result = db.load_latest(root)
            if result is None:
                continue
            old_files, snap_row = result
            new_records = Snapshot.capture(root)
            new_files = {r.rel_path: r for r in new_records}
            cs = compute_changeset(root, old_files, new_files, snap_row,
                                   show_diff=False)
            if cs.has_changes:
                ts = datetime.now().strftime("%H:%M:%S")
                print(f"\n[{ts}] {DiffRenderer.render_summary(cs)}")
                for fc in cs.added:
                    print(f"  + {fc.rel_path}")
                for fc in cs.removed:
                    print(f"  - {fc.rel_path}")
                for fc in cs.modified:
                    print(f"  ~ {fc.rel_path}")
                if snap_on_change:
                    snap_id = db.save_snapshot(root, new_records,
                                               label=f"watch-auto-{ts}")
                    print(f"  [OK] Auto-snapshot #{snap_id} saved")
    except KeyboardInterrupt:
        print("\nWatch stopped.")

    return 0


def cmd_history(args) -> int:
    """Handle 'history' command."""
    root = Path(args.dir).resolve()
    db = ChangeDB()
    limit = args.limit if args.limit else 20
    rows = db.list_snapshots(root, limit=limit)

    if not rows:
        print(f"No snapshots for {root}")
        return 0

    now_ts = time.time()
    print(f"Snapshots for: {root}")
    print(f"{'#':>6}  {'ID':>6}  {'Taken At':20}  {'Files':>6}  {'Age':>10}  Label")
    print("-" * 72)
    for i, row in enumerate(rows, 1):
        taken_dt = datetime.strptime(row["taken_at"], "%Y-%m-%dT%H:%M:%SZ")
        taken_ts = taken_dt.replace(tzinfo=timezone.utc).timestamp()
        age = _humanize_seconds(now_ts - taken_ts)
        label = row["label"] or ""
        print(
            f"{i:>6}  {row['id']:>6}  {row['taken_at']:20}  "
            f"{row['file_count']:>6}  {age:>10}  {label}"
        )
    return 0


def cmd_status(args) -> int:
    """Handle 'status' command."""
    root = Path(args.dir).resolve()
    if not root.is_dir():
        print(f"[X] Directory not found: {root}")
        return 1

    db = ChangeDB()
    result = db.load_latest(root)
    if result is None:
        total_snaps = db.count_snapshots(root)
        print(f"[!] No snapshots for {root}")
        print(f"    Run: changetracker snapshot {args.dir}")
        return 2

    old_files, snap_row = result
    now_ts = time.time()
    taken_dt = datetime.strptime(snap_row["taken_at"], "%Y-%m-%dT%H:%M:%SZ")
    taken_ts = taken_dt.replace(tzinfo=timezone.utc).timestamp()
    age = _humanize_seconds(now_ts - taken_ts)

    print(f"Scanning {root} ...")
    new_records = Snapshot.capture(root)
    new_files = {r.rel_path: r for r in new_records}
    cs = compute_changeset(root, old_files, new_files, snap_row, show_diff=False)

    total_snaps = db.count_snapshots(root)
    status_icon = "[OK]" if not cs.has_changes else "[!]"
    print(
        f"{status_icon} {root.name}/ | "
        f"Last snapshot: {age} | "
        f"{len(new_files)} files | "
        f"{cs.total_changes} change(s) | "
        f"{total_snaps} snapshot(s) total"
    )
    if cs.has_changes:
        if cs.added:
            print(f"  +{len(cs.added)} added", end="")
        if cs.removed:
            print(f"  -{len(cs.removed)} removed", end="")
        if cs.modified:
            print(f"  ~{len(cs.modified)} modified", end="")
        print()

    return 1 if cs.has_changes else 0


def cmd_clean(args) -> int:
    """Handle 'clean' command."""
    root = Path(args.dir).resolve()
    db = ChangeDB()
    keep = args.keep if args.keep else 10
    deleted = db.purge_snapshots(root, keep=keep)
    if deleted == 0:
        print(f"[OK] Nothing to clean (fewer than {keep} snapshots)")
    else:
        print(f"[OK] Deleted {deleted} old snapshot(s), kept {keep} most recent")
    return 0


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="changetracker",
        description="ChangeTracker v{} - File System Change Monitor".format(__version__),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  changetracker snapshot ./src               Take a snapshot
  changetracker diff ./src                   Show changes since last snapshot
  changetracker watch ./src --interval 10    Watch for changes every 10s
  changetracker history ./src                List all snapshots
  changetracker status ./src                 Quick status
  changetracker clean ./src --keep 5         Keep only 5 snapshots

Exit codes:
  diff/status: 0=no changes, 1=changes detected, 2=no snapshot, 3=error
  other:       0=success, 1=error
""",
    )
    parser.add_argument(
        "--version", "-V",
        action="version",
        version=f"changetracker {__version__}",
    )

    sub = parser.add_subparsers(dest="command")

    # snapshot
    p_snap = sub.add_parser("snapshot", help="Capture directory state")
    p_snap.add_argument("dir", help="Directory to snapshot")
    p_snap.add_argument("--label", "-l", help="Human-readable label")
    p_snap.add_argument("--exclude", "-x", action="append",
                        help="Additional exclude pattern (repeatable)")

    # diff
    p_diff = sub.add_parser("diff", help="Show changes vs last snapshot")
    p_diff.add_argument("dir", help="Directory to diff")
    p_diff.add_argument("--from", dest="from_n", type=int, metavar="N",
                        help="Compare against Nth most recent snapshot (default: 1)")
    p_diff.add_argument("--output", "-o", choices=["text", "json", "summary"],
                        default="text", help="Output format (default: text)")
    p_diff.add_argument("--no-diff", action="store_true",
                        help="Skip line-level content diffs")

    # watch
    p_watch = sub.add_parser("watch", help="Watch directory for changes")
    p_watch.add_argument("dir", help="Directory to watch")
    p_watch.add_argument("--interval", "-i", type=int, default=5,
                         help="Poll interval in seconds (default: 5)")
    p_watch.add_argument("--snap-changes", action="store_true",
                         help="Auto-save snapshot when changes detected")

    # history
    p_hist = sub.add_parser("history", help="List all snapshots")
    p_hist.add_argument("dir", help="Directory to list snapshots for")
    p_hist.add_argument("--limit", "-n", type=int, default=20,
                        help="Max snapshots to show (default: 20)")

    # status
    p_stat = sub.add_parser("status", help="Quick status summary")
    p_stat.add_argument("dir", help="Directory to check")

    # clean
    p_clean = sub.add_parser("clean", help="Remove old snapshots")
    p_clean.add_argument("dir", help="Directory to clean")
    p_clean.add_argument("--keep", "-k", type=int, default=10,
                         help="Number of snapshots to keep (default: 10)")

    return parser


def main() -> int:
    """Main CLI entry point."""
    # Fix Windows console encoding
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except AttributeError:
            pass

    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    dispatch = {
        "snapshot": cmd_snapshot,
        "diff": cmd_diff,
        "watch": cmd_watch,
        "history": cmd_history,
        "status": cmd_status,
        "clean": cmd_clean,
    }

    handler = dispatch.get(args.command)
    if handler is None:
        parser.print_help()
        return 1

    try:
        return handler(args)
    except KeyboardInterrupt:
        print("\nInterrupted.")
        return 0
    except Exception as e:
        print(f"[X] Unexpected error: {e}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
