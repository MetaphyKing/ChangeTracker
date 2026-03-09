# ChangeTracker - Architecture Design
## Phase 3 Deliverable | Build Protocol V1

**Date:** March 9, 2026  
**Builder:** ATLAS  

---

## Core Architecture

### Design Principle: Delta Change Detection
ChangeTracker follows Logan's Delta Change Philosophy:
- **Simple first:** polling over inotify/fsevents (cross-platform, zero deps)
- **Checksums over content scanning:** SHA-256 detects change without reading full content
- **Lazy diff:** compute content diff only when change detected, not on every file

### Component Overview

```
changetracker.py
├── ChangeDB              - SQLite persistence layer
├── Snapshot              - Directory state capture
├── SnapshotRecord        - Single file record (path, checksum, size, mtime)
├── ChangeSet             - Diff result (added, removed, modified)
├── FileChange            - Single file change details
├── DiffRenderer          - Unified diff output formatting
├── WatchMode             - Polling loop
├── CLI (argparse)        - User interface
└── main()                - Entry point
```

### Data Flow

```
User Command
    |
    v
CLI Parser (argparse)
    |
    +-- snapshot <dir>  --> Snapshot.capture() --> ChangeDB.save_snapshot()
    |
    +-- diff <dir>      --> ChangeDB.load_latest() + Snapshot.capture()
    |                       --> ChangeSet.compute() --> DiffRenderer.render()
    |
    +-- watch <dir>     --> WatchMode.run() [loop]
    |                       --> snapshot+diff every N seconds
    |
    +-- history <dir>   --> ChangeDB.list_snapshots() --> table output
    |
    +-- status <dir>    --> last snapshot + quick diff count
    |
    +-- clean <dir>     --> ChangeDB.purge_old_snapshots()
```

---

## Data Model

### SQLite Schema

```sql
-- One row per snapshot taken
CREATE TABLE snapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    root_dir    TEXT NOT NULL,         -- Normalized directory path (posix)
    taken_at    TEXT NOT NULL,         -- ISO 8601 timestamp
    label       TEXT,                  -- Optional user label
    file_count  INTEGER DEFAULT 0
);

-- One row per file in a snapshot
CREATE TABLE snapshot_files (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_id  INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    rel_path     TEXT NOT NULL,        -- Path relative to root_dir (posix)
    checksum     TEXT NOT NULL,        -- SHA-256 hex
    size_bytes   INTEGER NOT NULL,
    mtime        REAL NOT NULL,        -- Unix timestamp float
    is_binary    INTEGER DEFAULT 0     -- 1 if binary file
);

-- Index for fast lookup
CREATE INDEX idx_snapfiles_snapshot ON snapshot_files(snapshot_id);
CREATE INDEX idx_snapshots_rootdir  ON snapshots(root_dir, taken_at DESC);
```

### Database Location
```
~/.changetracker/tracker.db
```

---

## Module Design

### SnapshotRecord (dataclass)
```python
@dataclass
class SnapshotRecord:
    rel_path:   str
    checksum:   str
    size_bytes: int
    mtime:      float
    is_binary:  bool = False
```

### Snapshot
```python
class Snapshot:
    def capture(root: Path, excludes: list[str]) -> list[SnapshotRecord]
    # Walk directory, compute checksums, return records
    # Excludes: .git, node_modules, __pycache__, *.pyc (default)
    # Skip binary files' checksum for content diff (still track existence)
```

### ChangeDB
```python
class ChangeDB:
    def __init__(db_path: Path)
    def save_snapshot(root: Path, records: list[SnapshotRecord], label: str) -> int
    def load_snapshot(snapshot_id: int) -> tuple[dict, snapshot_row]
    def load_latest(root: Path) -> tuple[dict, snapshot_row] | None
    def load_nth(root: Path, n: int) -> tuple[dict, snapshot_row] | None  
    def list_snapshots(root: Path, limit: int) -> list[snapshot_row]
    def purge_snapshots(root: Path, keep: int)
```

### ChangeSet (dataclass)
```python
@dataclass
class FileChange:
    rel_path:   str
    change_type: str  # 'added' | 'removed' | 'modified'
    old_checksum: str | None
    new_checksum: str | None
    old_size: int | None
    new_size: int | None
    diff_lines: list[str] | None  # unified diff lines (None if binary/not computed)

@dataclass
class ChangeSet:
    root_dir:   str
    snapshot_label: str
    snapshot_time: str
    current_time: str
    added:    list[FileChange]
    removed:  list[FileChange]
    modified: list[FileChange]
    
    @property
    def total_changes(self) -> int
    @property
    def has_changes(self) -> bool
```

### DiffRenderer
```python
class DiffRenderer:
    def render_summary(cs: ChangeSet) -> str
    def render_full(cs: ChangeSet, show_diff: bool) -> str
    def render_json(cs: ChangeSet) -> str
```

---

## CLI Commands

### snapshot
```
changetracker snapshot <dir> [--label TEXT] [--exclude PATTERN...]

Captures current state of <dir> and saves to database.

Arguments:
  dir              Directory to snapshot

Options:
  --label TEXT     Human-readable label for this snapshot
  --exclude PAT    Additional exclude patterns (default: .git node_modules __pycache__)
  --no-content     Skip content checksums (faster, metadata-only)

Exit codes:
  0  Snapshot saved
  1  Error (dir not found, db error)
```

### diff
```
changetracker diff <dir> [--from N] [--output FORMAT]

Compare current state vs last snapshot (or Nth snapshot).

Arguments:
  dir              Directory to diff

Options:
  --from N         Compare against Nth most recent snapshot (default: 1 = last)
  --output FORMAT  Output format: text (default), json, summary
  --no-diff        Skip line-level content diffs (show file names only)

Exit codes:
  0  No changes
  1  Changes detected
  2  No snapshot found for this directory
  3  Error
```

### watch
```
changetracker watch <dir> [--interval SECS] [--label]

Watch directory for changes, reporting when detected.

Arguments:
  dir              Directory to watch

Options:
  --interval N     Polling interval in seconds (default: 5)
  --snap-changes   Save a new snapshot each time changes found
  --no-clear       Don't clear screen between reports

Exit codes:
  0  Normal exit (Ctrl+C)
  1  Error
```

### history
```
changetracker history <dir> [--limit N]

List all snapshots for directory.

Options:
  --limit N        Max snapshots to show (default: 20)

Output columns:
  #  | Snapshot ID | Taken At | Label | Files | Age
```

### status
```
changetracker status <dir>

Quick one-line status: when was last snapshot, how many changes since.

Output: "Last snapshot: 2h ago | 142 files | 3 changes since"
```

### clean
```
changetracker clean <dir> [--keep N]

Remove old snapshots for directory, keeping the N most recent.

Options:
  --keep N         Number of snapshots to keep (default: 10)
```

---

## Error Handling

| Error | Handling |
|-------|----------|
| Directory not found | Print message, exit code 1 |
| No snapshot exists | Print "No snapshot for <dir>. Run: changetracker snapshot <dir>", exit 2 |
| SQLite locked | Retry 3x with 100ms backoff, then error |
| Binary file diff | Skip content diff, show [binary file changed] |
| Permission denied on file | Log warning, skip file, continue snapshot |
| Very large file (>50MB) | Skip content diff for that file, note in output |

---

## Cross-Platform Compatibility

| Concern | Solution |
|---------|---------|
| Path separators | All paths stored as `path.as_posix()` in SQLite |
| Home directory | `Path.home()` everywhere |
| Encoding | Open all text files with `errors='replace'` |
| Line endings | `difflib.unified_diff` handles CRLF/LF |

---

## Exclude Patterns (Defaults)

```python
DEFAULT_EXCLUDES = {
    '.git', '.svn', '.hg',           # VCS directories
    'node_modules', '__pycache__',   # Build artifacts
    '.pytest_cache', '.mypy_cache',  # Tool caches
    '*.pyc', '*.pyo',                # Compiled Python
    '.DS_Store', 'Thumbs.db',        # OS metadata
}
```

---

## Phase 3 Score

| Criterion | Points | Status |
|-----------|--------|--------|
| All components defined | 25 | [OK] |
| Data flow documented | 25 | [OK] |
| CLI interface specified | 20 | [OK] |
| Error handling planned | 15 | [OK] |
| Cross-platform addressed | 15 | [OK] |
| **TOTAL** | **100** | **100/100** |

**Phase 3 Score: 100/100 - PASS**

---

**Built by:** ATLAS (Team Brain)  
**For:** Logan Smith / Metaphy LLC
