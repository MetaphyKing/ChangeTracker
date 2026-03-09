#!/usr/bin/env python3
"""
Comprehensive Test Suite for ChangeTracker v1.0.0

Tests cover:
- Core data structures (SnapshotRecord, FileChange, ChangeSet)
- Utility functions (_checksum, _is_binary, _humanize_bytes, etc.)
- Snapshot.capture() - directory scanning
- ChangeDB - SQLite persistence layer
- compute_changeset() - diff logic
- DiffRenderer - output formatting
- CLI commands (snapshot, diff, history, status, clean)
- Edge cases and error handling

Run: python test_changetracker.py

Builder: ATLAS (Team Brain)
For: Logan Smith / Metaphy LLC
"""

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import changetracker as ct


class TestDataClasses(unittest.TestCase):
    """Test data structure classes."""

    def test_snapshot_record_creation(self):
        """SnapshotRecord stores all fields correctly."""
        rec = ct.SnapshotRecord(
            rel_path="src/main.py",
            checksum="abc123",
            size_bytes=1024,
            mtime=1700000000.0,
            is_binary=False,
        )
        self.assertEqual(rec.rel_path, "src/main.py")
        self.assertEqual(rec.checksum, "abc123")
        self.assertEqual(rec.size_bytes, 1024)
        self.assertFalse(rec.is_binary)

    def test_snapshot_record_default_not_binary(self):
        """SnapshotRecord defaults to is_binary=False."""
        rec = ct.SnapshotRecord("a.txt", "def456", 100, 0.0)
        self.assertFalse(rec.is_binary)

    def test_file_change_creation(self):
        """FileChange stores change type correctly."""
        fc = ct.FileChange(
            rel_path="config.json",
            change_type="modified",
            old_checksum="aaa",
            new_checksum="bbb",
            old_size=100,
            new_size=120,
        )
        self.assertEqual(fc.change_type, "modified")
        self.assertEqual(fc.old_size, 100)
        self.assertEqual(fc.new_size, 120)

    def test_changeset_total_changes(self):
        """ChangeSet.total_changes counts all change types."""
        cs = ct.ChangeSet(
            root_dir="/tmp/test",
            snapshot_id=1,
            snapshot_label="test",
            snapshot_time="2026-01-01T00:00:00Z",
            current_time="2026-01-01T01:00:00Z",
        )
        cs.added = [ct.FileChange("a.txt", "added")]
        cs.removed = [ct.FileChange("b.txt", "removed"),
                      ct.FileChange("c.txt", "removed")]
        cs.modified = [ct.FileChange("d.txt", "modified")]
        self.assertEqual(cs.total_changes, 4)

    def test_changeset_has_changes_true(self):
        """ChangeSet.has_changes is True when files changed."""
        cs = ct.ChangeSet(
            root_dir="/tmp/test",
            snapshot_id=1,
            snapshot_label="",
            snapshot_time="2026-01-01T00:00:00Z",
            current_time="2026-01-01T01:00:00Z",
        )
        cs.added = [ct.FileChange("new.txt", "added")]
        self.assertTrue(cs.has_changes)

    def test_changeset_has_changes_false(self):
        """ChangeSet.has_changes is False when no changes."""
        cs = ct.ChangeSet(
            root_dir="/tmp/test",
            snapshot_id=1,
            snapshot_label="",
            snapshot_time="2026-01-01T00:00:00Z",
            current_time="2026-01-01T01:00:00Z",
        )
        self.assertFalse(cs.has_changes)
        self.assertEqual(cs.total_changes, 0)


class TestUtilityFunctions(unittest.TestCase):
    """Test utility/helper functions."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.tmppath = Path(self.tmpdir)

    def test_checksum_stable(self):
        """Same file content produces same checksum."""
        f = self.tmppath / "test.txt"
        f.write_text("hello world")
        c1 = ct._checksum(f)
        c2 = ct._checksum(f)
        self.assertEqual(c1, c2)
        self.assertEqual(len(c1), 64)  # SHA-256 hex = 64 chars

    def test_checksum_different_for_different_content(self):
        """Different file content produces different checksum."""
        f1 = self.tmppath / "a.txt"
        f2 = self.tmppath / "b.txt"
        f1.write_text("content A")
        f2.write_text("content B")
        self.assertNotEqual(ct._checksum(f1), ct._checksum(f2))

    def test_is_binary_text_file(self):
        """Text file is not detected as binary."""
        f = self.tmppath / "text.py"
        f.write_text("def hello(): return 42\n")
        self.assertFalse(ct._is_binary(f))

    def test_is_binary_binary_file(self):
        """File with null bytes is detected as binary."""
        f = self.tmppath / "binary.bin"
        f.write_bytes(b"\x00\x01\x02\x03binary data\x00")
        self.assertTrue(ct._is_binary(f))

    def test_humanize_bytes_bytes(self):
        """Small values shown as bytes."""
        self.assertIn("B", ct._humanize_bytes(500))

    def test_humanize_bytes_kb(self):
        """1024 bytes shown as KB."""
        result = ct._humanize_bytes(1024)
        self.assertIn("KB", result)

    def test_humanize_bytes_mb(self):
        """1MB shown as MB."""
        result = ct._humanize_bytes(1024 * 1024)
        self.assertIn("MB", result)

    def test_humanize_seconds_seconds(self):
        """Short duration shown as seconds."""
        result = ct._humanize_seconds(45)
        self.assertIn("s", result)

    def test_humanize_seconds_minutes(self):
        """Duration > 60s shown in minutes."""
        result = ct._humanize_seconds(125)
        self.assertIn("m", result)

    def test_humanize_seconds_hours(self):
        """Duration > 3600s shown in hours."""
        result = ct._humanize_seconds(7200)
        self.assertIn("h", result)

    def test_posix_path(self):
        """Path is converted to forward-slash notation."""
        p = Path("C:/Users/test/file.txt")
        result = ct._posix_path(p)
        self.assertNotIn("\\", result)

    def test_is_excluded_git(self):
        """'.git' is in default excludes."""
        self.assertTrue(ct._is_excluded(".git", ct.DEFAULT_EXCLUDES))

    def test_is_excluded_node_modules(self):
        """'node_modules' is excluded by default."""
        self.assertTrue(ct._is_excluded("node_modules", ct.DEFAULT_EXCLUDES))

    def test_is_excluded_normal_dir(self):
        """'src' is not excluded by default."""
        self.assertFalse(ct._is_excluded("src", ct.DEFAULT_EXCLUDES))

    def test_now_iso_format(self):
        """_now_iso() returns valid ISO 8601 format."""
        ts = ct._now_iso()
        self.assertRegex(ts, r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


class TestSnapshotCapture(unittest.TestCase):
    """Test Snapshot.capture() directory scanning."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.root = Path(self.tmpdir)

    def test_captures_files(self):
        """Snapshot captures files in directory."""
        (self.root / "a.txt").write_text("content a")
        (self.root / "b.txt").write_text("content b")
        records = ct.Snapshot.capture(self.root)
        paths = {r.rel_path for r in records}
        self.assertIn("a.txt", paths)
        self.assertIn("b.txt", paths)

    def test_captures_nested_files(self):
        """Snapshot captures files in subdirectories."""
        sub = self.root / "src"
        sub.mkdir()
        (sub / "main.py").write_text("print('hello')")
        records = ct.Snapshot.capture(self.root)
        paths = {r.rel_path for r in records}
        self.assertIn("src/main.py", paths)

    def test_excludes_git(self):
        """Snapshot excludes .git directory."""
        git = self.root / ".git"
        git.mkdir()
        (git / "config").write_text("[core]")
        (self.root / "README.md").write_text("# Test")
        records = ct.Snapshot.capture(self.root)
        paths = {r.rel_path for r in records}
        self.assertFalse(any(".git" in p for p in paths))
        self.assertIn("README.md", paths)

    def test_excludes_node_modules(self):
        """Snapshot excludes node_modules directory."""
        nm = self.root / "node_modules"
        nm.mkdir()
        (nm / "package.json").write_text("{}")
        (self.root / "index.js").write_text("console.log('hi')")
        records = ct.Snapshot.capture(self.root)
        paths = {r.rel_path for r in records}
        self.assertFalse(any("node_modules" in p for p in paths))

    def test_empty_directory(self):
        """Snapshot of empty directory returns empty list."""
        records = ct.Snapshot.capture(self.root)
        self.assertEqual(records, [])

    def test_record_has_checksum(self):
        """Each record has a non-empty checksum."""
        (self.root / "file.txt").write_text("data")
        records = ct.Snapshot.capture(self.root)
        self.assertEqual(len(records), 1)
        self.assertTrue(len(records[0].checksum) == 64)

    def test_record_has_size(self):
        """Each record has correct size_bytes."""
        content = "hello world"
        (self.root / "file.txt").write_text(content)
        records = ct.Snapshot.capture(self.root)
        self.assertEqual(len(records), 1)
        self.assertGreater(records[0].size_bytes, 0)

    def test_extra_excludes(self):
        """Custom exclude patterns are applied."""
        (self.root / "skip_me.log").write_text("log data")
        (self.root / "keep_me.txt").write_text("keep")
        records = ct.Snapshot.capture(self.root, extra_excludes=["skip_me.log"])
        paths = {r.rel_path for r in records}
        self.assertNotIn("skip_me.log", paths)
        self.assertIn("keep_me.txt", paths)


class TestChangeDB(unittest.TestCase):
    """Test the SQLite persistence layer."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.db_path = Path(self.tmpdir) / "test.db"
        self.db = ct.ChangeDB(db_path=self.db_path)
        self.root = Path(self.tmpdir) / "watched"
        self.root.mkdir()

    def test_db_created(self):
        """Database file is created on init."""
        self.assertTrue(self.db_path.exists())

    def test_save_and_load_snapshot(self):
        """Save a snapshot and load it back correctly."""
        records = [
            ct.SnapshotRecord("a.txt", "aaa111", 100, 1700000000.0),
            ct.SnapshotRecord("b.txt", "bbb222", 200, 1700000001.0),
        ]
        snap_id = self.db.save_snapshot(self.root, records, label="test")
        self.assertIsNotNone(snap_id)

        file_map, snap_row = self.db.load_snapshot(snap_id)
        self.assertEqual(len(file_map), 2)
        self.assertIn("a.txt", file_map)
        self.assertEqual(file_map["a.txt"].checksum, "aaa111")
        self.assertEqual(snap_row["label"], "test")

    def test_load_latest_returns_most_recent(self):
        """load_latest returns the most recent snapshot."""
        records1 = [ct.SnapshotRecord("a.txt", "hash1", 100, 1.0)]
        records2 = [ct.SnapshotRecord("a.txt", "hash2", 100, 2.0)]

        id1 = self.db.save_snapshot(self.root, records1, label="first")
        time.sleep(0.01)  # Ensure different timestamp
        id2 = self.db.save_snapshot(self.root, records2, label="second")

        result = self.db.load_latest(self.root)
        self.assertIsNotNone(result)
        _, snap_row = result
        self.assertEqual(snap_row["id"], id2)
        self.assertEqual(snap_row["label"], "second")

    def test_load_latest_no_snapshot_returns_none(self):
        """load_latest returns None when no snapshots exist."""
        other_root = Path(self.tmpdir) / "nonexistent"
        result = self.db.load_latest(other_root)
        self.assertIsNone(result)

    def test_load_nth_second_latest(self):
        """load_nth(2) returns second-to-last snapshot."""
        r1 = [ct.SnapshotRecord("f.txt", "h1", 10, 1.0)]
        r2 = [ct.SnapshotRecord("f.txt", "h2", 10, 2.0)]
        r3 = [ct.SnapshotRecord("f.txt", "h3", 10, 3.0)]

        id1 = self.db.save_snapshot(self.root, r1, label="first")
        time.sleep(0.01)
        id2 = self.db.save_snapshot(self.root, r2, label="second")
        time.sleep(0.01)
        id3 = self.db.save_snapshot(self.root, r3, label="third")

        result = self.db.load_nth(self.root, n=2)
        self.assertIsNotNone(result)
        _, snap_row = result
        self.assertEqual(snap_row["id"], id2)

    def test_list_snapshots(self):
        """list_snapshots returns correct number of rows."""
        for i in range(5):
            self.db.save_snapshot(self.root,
                                  [ct.SnapshotRecord(f"f{i}.txt", f"h{i}", 10, float(i))],
                                  label=f"snap{i}")
        rows = self.db.list_snapshots(self.root, limit=10)
        self.assertEqual(len(rows), 5)

    def test_purge_snapshots_keeps_n(self):
        """purge_snapshots keeps N most recent and deletes the rest."""
        for i in range(7):
            time.sleep(0.01)
            self.db.save_snapshot(self.root,
                                  [ct.SnapshotRecord("f.txt", f"h{i}", 10, float(i))],
                                  label=f"snap{i}")
        deleted = self.db.purge_snapshots(self.root, keep=3)
        self.assertEqual(deleted, 4)
        remaining = self.db.list_snapshots(self.root, limit=100)
        self.assertEqual(len(remaining), 3)

    def test_count_snapshots(self):
        """count_snapshots returns correct count."""
        self.assertEqual(self.db.count_snapshots(self.root), 0)
        self.db.save_snapshot(self.root, [], label="empty")
        self.assertEqual(self.db.count_snapshots(self.root), 1)

    def test_load_nonexistent_snapshot_raises(self):
        """Loading non-existent snapshot ID raises ValueError."""
        with self.assertRaises(ValueError):
            self.db.load_snapshot(99999)


class TestComputeChangeset(unittest.TestCase):
    """Test change detection logic."""

    def _make_snap_row(self, snap_id=1, label="test", taken_at=None):
        """Helper to create a fake snapshot row dict."""
        import sqlite3
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute(
            "CREATE TABLE snapshots (id INTEGER, root_dir TEXT, taken_at TEXT, label TEXT, file_count INTEGER)"
        )
        conn.execute(
            "INSERT INTO snapshots VALUES (?, ?, ?, ?, ?)",
            (snap_id, "/tmp/test", taken_at or "2026-01-01T00:00:00Z", label, 0)
        )
        conn.commit()
        return conn.execute("SELECT * FROM snapshots LIMIT 1").fetchone()

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.snap_row = self._make_snap_row()

    def test_no_changes(self):
        """Identical old and new state produces empty changeset."""
        files = {"a.txt": ct.SnapshotRecord("a.txt", "hash1", 100, 1.0)}
        cs = ct.compute_changeset(self.root, files, files, self.snap_row)
        self.assertFalse(cs.has_changes)
        self.assertEqual(cs.total_changes, 0)

    def test_added_file(self):
        """New file in current state is detected as added."""
        old = {}
        new = {"new.txt": ct.SnapshotRecord("new.txt", "hash1", 50, 1.0)}
        cs = ct.compute_changeset(self.root, old, new, self.snap_row, show_diff=False)
        self.assertEqual(len(cs.added), 1)
        self.assertEqual(cs.added[0].rel_path, "new.txt")
        self.assertEqual(cs.added[0].change_type, "added")

    def test_removed_file(self):
        """Missing file from current state is detected as removed."""
        old = {"gone.txt": ct.SnapshotRecord("gone.txt", "hash1", 50, 1.0)}
        new = {}
        cs = ct.compute_changeset(self.root, old, new, self.snap_row, show_diff=False)
        self.assertEqual(len(cs.removed), 1)
        self.assertEqual(cs.removed[0].rel_path, "gone.txt")

    def test_modified_file(self):
        """File with different checksum is detected as modified."""
        old = {"main.py": ct.SnapshotRecord("main.py", "hash_old", 100, 1.0)}
        new = {"main.py": ct.SnapshotRecord("main.py", "hash_new", 110, 2.0)}
        cs = ct.compute_changeset(self.root, old, new, self.snap_row, show_diff=False)
        self.assertEqual(len(cs.modified), 1)
        self.assertEqual(cs.modified[0].old_checksum, "hash_old")
        self.assertEqual(cs.modified[0].new_checksum, "hash_new")

    def test_unchanged_file_not_in_changes(self):
        """File with identical checksum is not in any change list."""
        files = {"config.json": ct.SnapshotRecord("config.json", "hash_same", 200, 1.0)}
        cs = ct.compute_changeset(self.root, files, files, self.snap_row)
        self.assertFalse(cs.has_changes)

    def test_multiple_changes(self):
        """Multiple changes at once are all detected."""
        old = {
            "keep.txt": ct.SnapshotRecord("keep.txt", "h1", 10, 1.0),
            "gone.txt": ct.SnapshotRecord("gone.txt", "h2", 20, 1.0),
            "mod.txt":  ct.SnapshotRecord("mod.txt",  "h3", 30, 1.0),
        }
        new = {
            "keep.txt": ct.SnapshotRecord("keep.txt", "h1", 10, 1.0),   # unchanged
            "new.txt":  ct.SnapshotRecord("new.txt",  "h4", 40, 2.0),   # added
            "mod.txt":  ct.SnapshotRecord("mod.txt",  "h5", 35, 2.0),   # modified
        }
        cs = ct.compute_changeset(self.root, old, new, self.snap_row, show_diff=False)
        self.assertEqual(len(cs.added), 1)
        self.assertEqual(len(cs.removed), 1)
        self.assertEqual(len(cs.modified), 1)
        self.assertEqual(cs.total_changes, 3)


class TestDiffRenderer(unittest.TestCase):
    """Test output rendering."""

    def _make_cs(self, added=0, removed=0, modified=0) -> ct.ChangeSet:
        cs = ct.ChangeSet(
            root_dir="/tmp/myproject",
            snapshot_id=5,
            snapshot_label="v1.0",
            snapshot_time="2026-03-09T10:00:00Z",
            current_time="2026-03-09T11:00:00Z",
        )
        for i in range(added):
            cs.added.append(ct.FileChange(f"new{i}.txt", "added",
                                          new_checksum="abc", new_size=100))
        for i in range(removed):
            cs.removed.append(ct.FileChange(f"del{i}.txt", "removed",
                                            old_checksum="def", old_size=50))
        for i in range(modified):
            cs.modified.append(ct.FileChange(
                f"mod{i}.py", "modified",
                old_checksum="ghi", new_checksum="jkl",
                old_size=200, new_size=210,
            ))
        return cs

    def test_summary_no_changes(self):
        """Summary shows [OK] when no changes."""
        cs = self._make_cs()
        result = ct.DiffRenderer.render_summary(cs)
        self.assertIn("[OK]", result)
        self.assertIn("No changes", result)

    def test_summary_with_changes(self):
        """Summary shows [!] and change counts."""
        cs = self._make_cs(added=2, removed=1)
        result = ct.DiffRenderer.render_summary(cs)
        self.assertIn("[!]", result)
        self.assertIn("+2", result)
        self.assertIn("-1", result)

    def test_full_render_no_changes(self):
        """Full render shows 'No changes detected' when clean."""
        cs = self._make_cs()
        result = ct.DiffRenderer.render_full(cs)
        self.assertIn("No changes", result)

    def test_full_render_shows_added_files(self):
        """Full render lists added files."""
        cs = self._make_cs(added=1)
        result = ct.DiffRenderer.render_full(cs)
        self.assertIn("ADDED", result)
        self.assertIn("new0.txt", result)

    def test_full_render_shows_removed_files(self):
        """Full render lists removed files."""
        cs = self._make_cs(removed=1)
        result = ct.DiffRenderer.render_full(cs)
        self.assertIn("REMOVED", result)
        self.assertIn("del0.txt", result)

    def test_full_render_shows_modified_files(self):
        """Full render lists modified files."""
        cs = self._make_cs(modified=1)
        result = ct.DiffRenderer.render_full(cs)
        self.assertIn("MODIFIED", result)
        self.assertIn("mod0.py", result)

    def test_json_render_is_valid_json(self):
        """JSON render produces valid parseable JSON."""
        cs = self._make_cs(added=1, modified=1)
        result = ct.DiffRenderer.render_json(cs)
        data = json.loads(result)
        self.assertEqual(data["snapshot_id"], 5)
        self.assertEqual(data["total_changes"], 2)
        self.assertEqual(len(data["added"]), 1)
        self.assertEqual(len(data["modified"]), 1)

    def test_json_render_contains_root_dir(self):
        """JSON render includes root_dir field."""
        cs = self._make_cs()
        data = json.loads(ct.DiffRenderer.render_json(cs))
        self.assertEqual(data["root_dir"], "/tmp/myproject")


class TestIntegration(unittest.TestCase):
    """Integration tests using real file system and database."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.root = Path(self.tmpdir) / "project"
        self.root.mkdir()
        self.db_path = Path(self.tmpdir) / "ct.db"
        self.db = ct.ChangeDB(db_path=self.db_path)

    def _snapshot(self, label="") -> int:
        records = ct.Snapshot.capture(self.root)
        return self.db.save_snapshot(self.root, records, label=label)

    def test_full_workflow_no_changes(self):
        """Full workflow: snapshot, no changes, diff shows clean."""
        (self.root / "main.py").write_text("print('hello')")
        snap_id = self._snapshot("initial")

        old_files, snap_row = self.db.load_latest(self.root)
        new_records = ct.Snapshot.capture(self.root)
        new_files = {r.rel_path: r for r in new_records}
        cs = ct.compute_changeset(self.root, old_files, new_files, snap_row,
                                  show_diff=False)
        self.assertFalse(cs.has_changes)

    def test_full_workflow_file_added(self):
        """Full workflow: snapshot, add file, diff detects addition."""
        (self.root / "existing.py").write_text("# exists")
        self._snapshot("before add")

        # Add a new file
        (self.root / "newfile.txt").write_text("brand new")

        old_files, snap_row = self.db.load_latest(self.root)
        new_records = ct.Snapshot.capture(self.root)
        new_files = {r.rel_path: r for r in new_records}
        cs = ct.compute_changeset(self.root, old_files, new_files, snap_row,
                                  show_diff=False)
        self.assertEqual(len(cs.added), 1)
        self.assertEqual(cs.added[0].rel_path, "newfile.txt")

    def test_full_workflow_file_modified(self):
        """Full workflow: snapshot, modify file, diff detects modification."""
        f = self.root / "config.json"
        f.write_text('{"version": 1}')
        self._snapshot("v1")

        # Modify file
        f.write_text('{"version": 2}')

        old_files, snap_row = self.db.load_latest(self.root)
        new_records = ct.Snapshot.capture(self.root)
        new_files = {r.rel_path: r for r in new_records}
        cs = ct.compute_changeset(self.root, old_files, new_files, snap_row,
                                  show_diff=False)
        self.assertEqual(len(cs.modified), 1)
        self.assertEqual(cs.modified[0].rel_path, "config.json")

    def test_full_workflow_file_deleted(self):
        """Full workflow: snapshot, delete file, diff detects removal."""
        f = self.root / "temp.log"
        f.write_text("log data")
        self._snapshot("with log")

        # Delete file
        f.unlink()

        old_files, snap_row = self.db.load_latest(self.root)
        new_records = ct.Snapshot.capture(self.root)
        new_files = {r.rel_path: r for r in new_records}
        cs = ct.compute_changeset(self.root, old_files, new_files, snap_row,
                                  show_diff=False)
        self.assertEqual(len(cs.removed), 1)
        self.assertEqual(cs.removed[0].rel_path, "temp.log")

    def test_multiple_snapshots_nth_access(self):
        """load_nth retrieves correct historical snapshot."""
        (self.root / "f.txt").write_text("v1")
        self.db.save_snapshot(self.root, ct.Snapshot.capture(self.root), label="snap1")
        time.sleep(0.01)
        (self.root / "f.txt").write_text("v2")
        self.db.save_snapshot(self.root, ct.Snapshot.capture(self.root), label="snap2")
        time.sleep(0.01)
        (self.root / "f.txt").write_text("v3")
        self.db.save_snapshot(self.root, ct.Snapshot.capture(self.root), label="snap3")

        _, snap1 = self.db.load_nth(self.root, n=3)
        _, snap2 = self.db.load_nth(self.root, n=2)
        _, snap3 = self.db.load_nth(self.root, n=1)
        self.assertEqual(snap1["label"], "snap1")
        self.assertEqual(snap2["label"], "snap2")
        self.assertEqual(snap3["label"], "snap3")


class TestCLICommands(unittest.TestCase):
    """Test CLI command functions via args namespace."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.root = Path(self.tmpdir) / "watched"
        self.root.mkdir()
        self.db_path = Path(self.tmpdir) / "ct.db"

    def _make_args(self, **kwargs):
        """Create a simple namespace for args."""
        import types
        args = types.SimpleNamespace(**kwargs)
        return args

    def _patch_db(self):
        """Monkey-patch ChangeDB to use test database."""
        original_init = ct.ChangeDB.__init__
        db_path = self.db_path

        def patched_init(self_db, db_path_arg=None):
            original_init(self_db, db_path=db_path)

        ct.ChangeDB.__init__ = patched_init
        return original_init

    def _restore_db(self, original_init):
        ct.ChangeDB.__init__ = original_init

    def test_snapshot_command_success(self):
        """snapshot command returns 0 for valid directory."""
        orig = self._patch_db()
        try:
            (self.root / "test.py").write_text("# test")
            args = self._make_args(dir=str(self.root), label="test", exclude=None)
            result = ct.cmd_snapshot(args)
            self.assertEqual(result, 0)
        finally:
            self._restore_db(orig)

    def test_snapshot_command_invalid_dir(self):
        """snapshot command returns 1 for non-existent directory."""
        args = self._make_args(dir="/nonexistent/path/xyz", label=None, exclude=None)
        result = ct.cmd_snapshot(args)
        self.assertEqual(result, 1)

    def test_diff_command_no_snapshot_returns_2(self):
        """diff command returns 2 when no snapshot exists."""
        orig = self._patch_db()
        try:
            args = self._make_args(
                dir=str(self.root),
                from_n=None,
                output="text",
                no_diff=False,
            )
            result = ct.cmd_diff(args)
            self.assertEqual(result, 2)
        finally:
            self._restore_db(orig)

    def test_history_command_empty(self):
        """history command prints no-snapshot message for new dir."""
        orig = self._patch_db()
        try:
            args = self._make_args(dir=str(self.root), limit=20)
            result = ct.cmd_history(args)
            self.assertEqual(result, 0)
        finally:
            self._restore_db(orig)

    def test_status_command_no_snapshot_returns_2(self):
        """status command returns 2 when no snapshot exists."""
        orig = self._patch_db()
        try:
            args = self._make_args(dir=str(self.root))
            result = ct.cmd_status(args)
            self.assertEqual(result, 2)
        finally:
            self._restore_db(orig)

    def test_clean_command_no_snapshots(self):
        """clean command handles empty snapshot list gracefully."""
        orig = self._patch_db()
        try:
            args = self._make_args(dir=str(self.root), keep=10)
            result = ct.cmd_clean(args)
            self.assertEqual(result, 0)
        finally:
            self._restore_db(orig)

    def test_diff_command_invalid_dir(self):
        """diff command returns 1 for non-existent directory."""
        args = self._make_args(
            dir="/no/such/directory",
            from_n=None,
            output="text",
            no_diff=False,
        )
        result = ct.cmd_diff(args)
        self.assertEqual(result, 1)

    def test_status_command_invalid_dir(self):
        """status command returns 1 for non-existent directory."""
        args = self._make_args(dir="/no/such/directory")
        result = ct.cmd_status(args)
        self.assertEqual(result, 1)


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and boundary conditions."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.root = Path(self.tmpdir)

    def test_empty_directory_snapshot(self):
        """Snapshot of empty directory stores zero records."""
        empty = self.root / "empty"
        empty.mkdir()
        db = ct.ChangeDB(db_path=self.root / "ct.db")
        snap_id = db.save_snapshot(empty, [], label="empty")
        file_map, snap_row = db.load_snapshot(snap_id)
        self.assertEqual(len(file_map), 0)
        self.assertEqual(snap_row["file_count"], 0)

    def test_snapshot_with_binary_file(self):
        """Binary files are captured but marked as binary."""
        binfile = self.root / "data.bin"
        binfile.write_bytes(b"\x00\x01\x02\x03" * 100)
        records = ct.Snapshot.capture(self.root)
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0].is_binary)

    def test_very_long_path_handled(self):
        """Files in deep nested directories are captured correctly."""
        deep = self.root / "a" / "b" / "c" / "d"
        deep.mkdir(parents=True)
        (deep / "file.txt").write_text("deep file")
        records = ct.Snapshot.capture(self.root)
        self.assertEqual(len(records), 1)
        self.assertIn("a/b/c/d/file.txt", records[0].rel_path)

    def test_multiple_directories_isolated(self):
        """Snapshots for different directories don't interfere."""
        dir1 = self.root / "dir1"
        dir2 = self.root / "dir2"
        dir1.mkdir()
        dir2.mkdir()
        (dir1 / "file1.txt").write_text("dir1 content")
        (dir2 / "file2.txt").write_text("dir2 content")

        db = ct.ChangeDB(db_path=self.root / "ct.db")
        records1 = ct.Snapshot.capture(dir1)
        records2 = ct.Snapshot.capture(dir2)
        db.save_snapshot(dir1, records1, label="dir1")
        db.save_snapshot(dir2, records2, label="dir2")

        result1 = db.load_latest(dir1)
        result2 = db.load_latest(dir2)

        files1, _ = result1
        files2, _ = result2
        self.assertIn("file1.txt", files1)
        self.assertNotIn("file2.txt", files1)
        self.assertIn("file2.txt", files2)
        self.assertNotIn("file1.txt", files2)

    def test_changeset_sorted_paths(self):
        """ChangeSet lists changes in sorted path order."""
        old = {}
        new = {
            "z.txt": ct.SnapshotRecord("z.txt", "h1", 10, 1.0),
            "a.txt": ct.SnapshotRecord("a.txt", "h2", 10, 1.0),
            "m.txt": ct.SnapshotRecord("m.txt", "h3", 10, 1.0),
        }
        import sqlite3
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE s (id INTEGER, root_dir TEXT, taken_at TEXT, label TEXT, file_count INTEGER)")
        conn.execute("INSERT INTO s VALUES (1, '/t', '2026-01-01T00:00:00Z', '', 0)")
        snap_row = conn.execute("SELECT * FROM s LIMIT 1").fetchone()

        cs = ct.compute_changeset(Path(self.tmpdir), old, new, snap_row, show_diff=False)
        paths = [fc.rel_path for fc in cs.added]
        self.assertEqual(paths, sorted(paths))


def run_tests():
    """Run all tests with summary output."""
    print("=" * 72)
    print("TESTING: ChangeTracker v1.0.0")
    print("Builder: ATLAS | Team Brain | Logan Smith / Metaphy LLC")
    print("=" * 72)

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestDataClasses,
        TestUtilityFunctions,
        TestSnapshotCapture,
        TestChangeDB,
        TestComputeChangeset,
        TestDiffRenderer,
        TestIntegration,
        TestCLICommands,
        TestEdgeCases,
    ]

    for cls in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(cls))

    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    result = runner.run(suite)

    total = result.testsRun
    passed = total - len(result.failures) - len(result.errors)

    print("\n" + "=" * 72)
    print(f"TESTING: ChangeTracker v1.0.0")
    print("=" * 72)
    print(f"RESULTS: {total} tests run")
    print(f"[OK] Passed: {passed}")
    if result.failures:
        print(f"[X] Failed: {len(result.failures)}")
    if result.errors:
        print(f"[X] Errors: {len(result.errors)}")
    print("=" * 72)

    if result.wasSuccessful():
        print("[OK] ALL TESTS PASSED! Quality Gate 1 (TEST) PASSED")
    else:
        print("[X] SOME TESTS FAILED - Do not proceed to Phase 6")

    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(run_tests())
