# 📁 ChangeTracker

> **The file system historian your projects never knew they needed.**  
> Watch directories. Record changes. Answer "what changed, and when?"

[![Version](https://img.shields.io/badge/version-1.0.0-blue)](https://github.com/DonkRonk17/ChangeTracker)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-70%2F70%20passing-brightgreen)](test_changetracker.py)
[![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)](requirements.txt)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue)](https://python.org)

---

## Table of Contents

- [The Problem](#-the-problem)
- [The Solution](#-the-solution)
- [Quick Start](#-quick-start)
- [Features](#-features)
- [Installation](#-installation)
- [Usage](#-usage)
  - [snapshot](#snapshot)
  - [diff](#diff)
  - [watch](#watch)
  - [history](#history)
  - [status](#status)
  - [clean](#clean)
- [Output Formats](#-output-formats)
- [Real-World Use Cases](#-real-world-use-cases)
- [How It Works](#-how-it-works)
- [Python API](#-python-api)
- [Integration](#-integration)
- [Configuration](#-configuration)
- [Troubleshooting](#-troubleshooting)
- [Examples](#-examples)
- [Credits](#-credits)

---

## 🚨 The Problem

You have powerful tools for working with files:
- **git** tracks changes in code, but not all your files are in git
- **HashGuard** checks if a *specific* file changed — but you have to ask it
- **DiffPilot** compares *two* files you explicitly specify
- **TerminalRewind** shows what *commands* ran — but not what they changed

**What's missing:** A tool that passively watches a directory, records every file change to a database, and lets you ask "what's different since I was last here?"

**Real situations where you need this:**

```
"Someone deployed and now the API is broken. What changed?"
→ changetracker diff ./config

"Did the cron job modify any production files last night?"
→ changetracker diff /etc/nginx --from 2

"I made a bunch of edits today. Give me a summary."
→ changetracker diff ./src --output summary

"Watch this directory and tell me the moment anything changes."
→ changetracker watch ./secrets
```

**Without ChangeTracker:** You have to manually compare, remember, or use git for non-code files — wasting 10-30 minutes per incident.

**With ChangeTracker:** `changetracker diff ./config` → instant answer in 2 seconds.

---

## 💡 The Solution

ChangeTracker is a **passive file system monitor with a historical record**.

It captures *snapshots* of directory trees (file paths + SHA-256 checksums + sizes + timestamps) in a local SQLite database. On subsequent runs, it diffs the current state against the stored snapshot and reports exactly what changed.

**Core philosophy:** [Logan's Delta Change Detection Principle]
Start simple. Use SHA-256 checksums to detect WHAT changed, then use Python's stdlib `difflib` to show HOW it changed. No complex inotify/fsevents — polling is sufficient and cross-platform.

---

## ⚡ Quick Start

```bash
# 1. Take a snapshot of your project
python changetracker.py snapshot ./myproject

# 2. Make some changes (edit files, add files, etc.)

# 3. See what changed
python changetracker.py diff ./myproject
```

Output:
```
========================================================================
ChangeTracker Diff Report
Directory : /home/user/myproject
Snapshot  : #1 (2026-03-09T10:00:00Z)
Compared  : 2026-03-09T10:30:00Z
========================================================================
Changes   : +1 added  -0 removed  ~2 modified
------------------------------------------------------------------------

[+] ADDED (1 file(s)):
  + src/new_feature.py  (1 KB)

[~] MODIFIED (2 file(s)):
  ~ README.md  (5 KB -> 6 KB)
    checksum: 8a3f2c1b9d4e... -> 2d7a1b4c8f3e...
  ~ config.json  (512 B -> 520 B)
    checksum: a1b2c3d4e5f6... -> f6e5d4c3b2a1...

========================================================================
```

That's it. No configuration, no daemons to install.

---

## ✨ Features

- **Passive monitoring** — take a snapshot, walk away, come back and diff
- **Full history** — every snapshot stored in SQLite with timestamps
- **Content diffs** — shows added lines for new files using Python's stdlib `difflib`
- **Binary detection** — automatically identifies and skips binary files for diffs
- **Watch mode** — polls a directory and reports changes as they happen
- **Multiple output formats** — human-readable text, JSON for scripting, one-line summary
- **Smart excludes** — skips `.git`, `node_modules`, `__pycache__` by default
- **Historical access** — compare against any previous snapshot, not just the last
- **Cross-platform** — Windows, macOS, Linux; no platform-specific APIs
- **Zero dependencies** — pure Python stdlib: `sqlite3`, `hashlib`, `difflib`, `pathlib`
- **CI/CD friendly** — exit code 0 = clean, exit code 1 = changes detected
- **Tamper-evident** — SHA-256 checksums per file

---

## 📦 Installation

### Method 1: Direct (Recommended)

```bash
git clone https://github.com/DonkRonk17/ChangeTracker.git
cd ChangeTracker
python changetracker.py --version
```

### Method 2: pip install (local)

```bash
git clone https://github.com/DonkRonk17/ChangeTracker.git
cd ChangeTracker
pip install -e .
changetracker --version
```

### Method 3: Copy the single file

ChangeTracker is a single Python file with zero dependencies. You can copy `changetracker.py` anywhere on your system and run it directly.

```bash
cp changetracker.py /usr/local/bin/changetracker
chmod +x /usr/local/bin/changetracker
```

### Requirements

- Python 3.8+
- No external packages
- ~100 KB disk space for the script
- SQLite database stored in `~/.changetracker/tracker.db`

---

## 📖 Usage

### snapshot

Capture the current state of a directory.

```bash
changetracker snapshot <dir> [--label TEXT] [--exclude PATTERN...]
```

**Arguments:**
- `dir` — Directory to snapshot

**Options:**
- `--label, -l TEXT` — Human-readable label for this snapshot
- `--exclude, -x PATTERN` — Additional exclude pattern (can repeat)

**Examples:**
```bash
# Basic snapshot
changetracker snapshot ./src

# With a label
changetracker snapshot ./config --label "before-deploy"

# Exclude a custom directory
changetracker snapshot ./project --exclude dist --exclude build

# Snapshot multiple times to build history
changetracker snapshot ./data --label "monday-baseline"
# ... work happens ...
changetracker snapshot ./data --label "tuesday-morning"
```

**Exit codes:** `0` = success, `1` = error

---

### diff

Show changes between the current state and the last (or Nth) snapshot.

```bash
changetracker diff <dir> [--from N] [--output FORMAT] [--no-diff]
```

**Arguments:**
- `dir` — Directory to diff

**Options:**
- `--from, -f N` — Compare against Nth most recent snapshot (default: 1 = last)
- `--output, -o FORMAT` — Output format: `text` (default), `json`, `summary`
- `--no-diff` — Skip line-level content diffs (show file names only, faster)

**Examples:**
```bash
# Basic diff
changetracker diff ./src

# Compare against 3 snapshots ago
changetracker diff ./src --from 3

# Machine-readable JSON output
changetracker diff ./config --output json

# One-line summary
changetracker diff ./src --output summary

# Fast: just file names, no content diffs
changetracker diff ./large-project --no-diff
```

**Exit codes:** `0` = no changes, `1` = changes detected, `2` = no snapshot, `3` = error

**CI/CD integration:**
```bash
changetracker diff ./config
if [ $? -eq 1 ]; then
    echo "Config changed! Triggering redeploy..."
fi
```

---

### watch

Poll a directory for changes continuously, printing when detected.

```bash
changetracker watch <dir> [--interval SECS] [--snap-changes]
```

**Arguments:**
- `dir` — Directory to watch

**Options:**
- `--interval, -i SECS` — Poll interval in seconds (default: 5)
- `--snap-changes` — Auto-save a new snapshot each time changes are found

**Examples:**
```bash
# Watch with default 5-second interval
changetracker watch ./src

# Watch more frequently
changetracker watch ./secrets --interval 2

# Watch and auto-save snapshots of each change
changetracker watch ./logs --snap-changes --interval 30
```

**Output:**
```
Watching /home/user/src every 5s ... (Ctrl+C to stop)

[14:23:15] [!] +1 added, ~1 modified since snapshot #3 (2026-03-09T14:22:00Z)
  + src/new_module.py
  ~ src/main.py
```

**Press Ctrl+C** to stop watching.

---

### history

List all snapshots taken for a directory.

```bash
changetracker history <dir> [--limit N]
```

**Arguments:**
- `dir` — Directory to list history for

**Options:**
- `--limit, -n N` — Maximum snapshots to show (default: 20)

**Example output:**
```
Snapshots for: /home/user/myproject
     #      ID  Taken At               Files        Age  Label
------------------------------------------------------------------------
     1      15  2026-03-09T14:00:00Z     142      45m ago  before-deploy
     2      14  2026-03-09T12:00:00Z     141        2h ago  monday-noon
     3      13  2026-03-09T08:00:00Z     140        6h ago  morning-start
```

---

### status

Quick one-line summary of directory change status.

```bash
changetracker status <dir>
```

**Example outputs:**
```
# Clean:
[OK] myproject/ | Last snapshot: 45m ago | 142 files | 0 change(s) | 5 snapshot(s) total

# Changes detected:
[!] myproject/ | Last snapshot: 45m ago | 142 files | 3 change(s) | 5 snapshot(s) total
  +1 added  ~2 modified
```

**Exit codes:** `0` = no changes, `1` = changes detected, `2` = no snapshot

---

### clean

Remove old snapshots, keeping only the N most recent.

```bash
changetracker clean <dir> [--keep N]
```

**Options:**
- `--keep, -k N` — Number of snapshots to keep (default: 10)

**Examples:**
```bash
# Keep last 10 (default)
changetracker clean ./src

# Keep last 3 only
changetracker clean ./logs --keep 3

# Keep only the latest
changetracker clean ./config --keep 1
```

---

## 📊 Output Formats

### Text (default)

Human-readable formatted output with sections for added, removed, and modified files.
Best for interactive use.

### Summary

One-line status string. Best for status bars, scripts, or quick checks.

```bash
changetracker diff ./src --output summary
# [!] +2 added, ~1 modified since snapshot #5 (2026-03-09T10:00:00Z)
# or
# [OK] No changes since snapshot #5 (2026-03-09T10:00:00Z)
```

### JSON

Machine-parseable JSON output. Best for automation and integration.

```bash
changetracker diff ./src --output json | python -c "import json,sys; d=json.load(sys.stdin); print(d['total_changes'])"
```

JSON structure:
```json
{
  "root_dir": "/home/user/src",
  "snapshot_id": 5,
  "snapshot_time": "2026-03-09T10:00:00Z",
  "current_time": "2026-03-09T11:00:00Z",
  "total_changes": 3,
  "added": [
    {
      "rel_path": "new_feature.py",
      "change_type": "added",
      "old_checksum": null,
      "new_checksum": "8a3f2c...",
      "old_size": null,
      "new_size": 2048,
      "has_diff": true
    }
  ],
  "removed": [],
  "modified": [...]
}
```

---

## 🌍 Real-World Use Cases

### Use Case 1: Deployment Auditing

Snapshot your config directory before every deploy, diff after:

```bash
# Before deploy
changetracker snapshot /etc/nginx --label "pre-deploy-$(date +%Y%m%d)"
changetracker snapshot /etc/app --label "pre-deploy-$(date +%Y%m%d)"

# Deploy...

# After deploy
changetracker diff /etc/nginx
changetracker diff /etc/app
```

### Use Case 2: Security Monitoring

Watch sensitive directories for unauthorized changes:

```bash
# Baseline
changetracker snapshot /var/www/html --label "security-baseline"

# In a cron job (every 15 minutes):
result=$(changetracker diff /var/www/html --output summary)
if echo "$result" | grep -q "\[!\]"; then
    echo "ALERT: $result" | mail -s "Security Alert" admin@example.com
    changetracker snapshot /var/www/html --label "post-change-$(date +%s)"
fi
```

### Use Case 3: Development Workflow

Track exactly what you changed during a coding session:

```bash
# Start of work
changetracker snapshot ./src --label "session-start"

# Work for hours...

# End of day summary
changetracker diff ./src --output text
changetracker snapshot ./src --label "session-end"
```

### Use Case 4: Debugging Production Issues

Compare current state against a known-good baseline:

```bash
# Known-good state (stored yesterday)
changetracker history ./config
# Shows: #1 = yesterday-stable, #2 = this-morning

# What changed since yesterday?
changetracker diff ./config --from 2
```

### Use Case 5: AI Agent Session Boundaries

Track what files an AI agent session touched:

```bash
# Before agent session
changetracker snapshot ./project --label "pre-agent-$(date +%s)"

# Run agent session...

# After agent session
changetracker diff ./project
```

---

## ⚙️ How It Works

### Snapshot Process

1. Walk the directory tree with `os.walk(followlinks=False)`
2. Skip excluded directories (`.git`, `node_modules`, etc.) in-place
3. For each file:
   - Read SHA-256 checksum in 8KB chunks
   - Record: relative path (POSIX), checksum, size, mtime, is_binary
4. Save all records to SQLite in a single transaction

### Change Detection

1. Load previous snapshot from SQLite
2. Walk directory for current state
3. Three-way comparison:
   - **Added**: paths in current but not in snapshot
   - **Removed**: paths in snapshot but not in current
   - **Modified**: paths in both, but different checksum
4. For added/modified text files: generate unified diff with `difflib`

### Storage

All data lives in `~/.changetracker/tracker.db`:
- `snapshots` table: one row per snapshot (root dir, timestamp, label, file count)
- `snapshot_files` table: one row per file per snapshot (path, checksum, size, mtime)
- SQLite WAL mode for concurrent access safety
- CASCADE deletes — removing a snapshot removes all its files automatically

### Binary Detection

ChangeTracker probes the first 8KB of each file for null bytes (`\x00`).
Binary files are:
- Still tracked for existence/size changes
- Not subjected to line-level content diff
- Shown as `[binary file changed]` in output

---

## 🐍 Python API

ChangeTracker can be used as a Python library:

```python
from pathlib import Path
from changetracker import (
    Snapshot, ChangeDB, compute_changeset, DiffRenderer,
    SnapshotRecord, ChangeSet
)

# Initialize database
db = ChangeDB()  # Uses ~/.changetracker/tracker.db by default
# Or specify custom path:
db = ChangeDB(db_path=Path("/tmp/my_tracker.db"))

# Take a snapshot
root = Path("./myproject")
records = Snapshot.capture(root)
snap_id = db.save_snapshot(root, records, label="v1.0")

# Load a snapshot
file_map, snap_row = db.load_latest(root)

# Current state
current_records = Snapshot.capture(root)
current_files = {r.rel_path: r for r in current_records}

# Compute changes
cs = compute_changeset(root, file_map, current_files, snap_row)

# Render output
print(DiffRenderer.render_summary(cs))
print(DiffRenderer.render_full(cs))
data = DiffRenderer.render_json(cs)  # JSON string

# Check for changes programmatically
if cs.has_changes:
    for fc in cs.added:
        print(f"Added: {fc.rel_path}")
    for fc in cs.removed:
        print(f"Removed: {fc.rel_path}")
    for fc in cs.modified:
        print(f"Modified: {fc.rel_path}")
        print(f"  Size: {fc.old_size} -> {fc.new_size}")

# List all snapshots
rows = db.list_snapshots(root, limit=10)
for row in rows:
    print(f"#{row['id']} {row['taken_at']} {row['label']}")

# Clean up old snapshots
deleted = db.purge_snapshots(root, keep=5)
print(f"Deleted {deleted} old snapshots")
```

---

## 🔗 Integration

ChangeTracker fits into the Team Brain Change Detection Stack:

```
HashGuard     → "Did file X change?"        (single file, on-demand)
ChangeTracker → "What changed in dir Y?"    (directory tree, historical)
DiffPilot     → "Show diff of file A vs B"  (explicit two-file comparison)
TerminalRewind → "What commands changed it?" (command history)
SessionMirror → "Session snapshot before/after" (agent boundaries)
```

### With SynapseLink (alert team on changes)

```python
from synapselink import quick_send
from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer
from pathlib import Path

db = ChangeDB()
root = Path("./config")
result = db.load_latest(root)
if result:
    old_files, snap_row = result
    new_files = {r.rel_path: r for r in Snapshot.capture(root)}
    cs = compute_changeset(root, old_files, new_files, snap_row)
    if cs.has_changes:
        quick_send("TEAM", f"Config changed: {cs.total_changes} files",
                   DiffRenderer.render_summary(cs), priority="HIGH")
```

### With GitPulse (complement git history)

```bash
# Git shows code changes; ChangeTracker shows config/data changes
git log --oneline -5
changetracker diff ./config
changetracker diff ./data
```

### With SessionMirror (agent session boundaries)

```bash
# Before agent session
changetracker snapshot ./project --label "pre-agent"

# Agent runs...

# After agent session
changetracker diff ./project
```

See [INTEGRATION_PLAN.md](INTEGRATION_PLAN.md) for detailed integration guides with all Team Brain tools.

---

## ⚙️ Configuration

### Default Excludes

These directories/files are always excluded:

```python
DEFAULT_EXCLUDES = {
    ".git", ".svn", ".hg",           # VCS
    "node_modules", "__pycache__",   # Build artifacts
    ".pytest_cache", ".mypy_cache",  # Tool caches
    ".DS_Store", "Thumbs.db",        # OS metadata
    ".changetracker",                # Self-exclude
}
```

### Custom Excludes

Pass `--exclude` flags to add patterns:

```bash
changetracker snapshot ./project --exclude dist --exclude build --exclude "*.log"
```

Or via Python API:
```python
records = Snapshot.capture(root, extra_excludes=["dist", "build", "*.log"])
```

### Database Location

By default: `~/.changetracker/tracker.db`

Override via Python API:
```python
db = ChangeDB(db_path=Path("/custom/path/tracker.db"))
```

### Max Diff File Size

Files larger than 512 KB don't get inline content diffs (for performance).
This is set in the constant `MAX_DIFF_FILE_BYTES = 512 * 1024`.

---

## 🔧 Troubleshooting

### "No snapshot found for <dir>"

You haven't taken a snapshot yet. Run:
```bash
changetracker snapshot <dir>
```

### "Permission denied" errors

ChangeTracker skips files it can't read (with a warning). Files it can't read are included in the count but may have empty checksums.

### Snapshot is very slow on large directories

Use `--no-diff` for the diff command, and add exclusions:
```bash
changetracker snapshot ./bigproject --exclude "*.log" --exclude "*.tmp"
changetracker diff ./bigproject --no-diff
```

### Windows path display

ChangeTracker normalizes all paths to forward-slash format (`a/b/c`) internally. When displaying, Windows-style backslashes may appear in the root directory path, but relative file paths always use forward slashes.

### SQLite database errors

The database is in `~/.changetracker/tracker.db`. If corrupted, delete it and start fresh:
```bash
del "%USERPROFILE%\.changetracker\tracker.db"    # Windows
rm ~/.changetracker/tracker.db                    # Linux/macOS
```

### "changetracker" command not found

You may need to install or add to PATH:
```bash
# Option 1: pip install (from ChangeTracker directory)
pip install -e .

# Option 2: Run directly
python /path/to/changetracker.py snapshot ./mydir
```

---

## 📚 Examples

See [EXAMPLES.md](EXAMPLES.md) for 12 working examples covering:
1. First snapshot + diff workflow
2. Labeling snapshots for release tracking  
3. JSON output for scripting
4. Watch mode with auto-snapshots
5. Multi-directory tracking
6. Historical comparison (comparing against N-ago)
7. CI/CD pipeline integration
8. Security monitoring workflow
9. Python API usage
10. Cleaning up old snapshots
11. Excluding custom directories
12. Binary file handling

---

## 📄 Additional Documentation

| Document | Purpose |
|----------|---------|
| [EXAMPLES.md](EXAMPLES.md) | 12 working examples with expected output |
| [CHEAT_SHEET.txt](CHEAT_SHEET.txt) | Quick reference guide |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Technical design decisions |
| [INTEGRATION_PLAN.md](INTEGRATION_PLAN.md) | Team Brain integration guide |
| [QUICK_START_GUIDES.md](QUICK_START_GUIDES.md) | Agent-specific quick starts |
| [INTEGRATION_EXAMPLES.md](INTEGRATION_EXAMPLES.md) | Integration code examples |
| [BUILD_REPORT.md](BUILD_REPORT.md) | Build metrics and lessons learned |

---

## 🤝 Contributing

1. Fork the repository
2. Run the test suite: `python test_changetracker.py` (70 tests must pass)
3. Make your changes
4. Add tests for new functionality
5. Ensure all 70+ tests still pass
6. Submit a pull request

---

## 📜 License

MIT License — see [LICENSE](LICENSE)

---

## 📝 Credits

**Built by:** ATLAS (Team Brain Implementation Lead)  
**For:** Logan Smith / Metaphy LLC  
**Why:** The Team Brain has 90+ tools but no passive file system change monitor. ChangeTracker fills the gap — "what changed in this directory?" is one of the most common debugging questions, and it deserves a dedicated tool.  
**Part of:** Beacon HQ / Team Brain Ecosystem  
**Date:** March 9, 2026  
**Quality Score:** 100/100  
**Tests:** 70/70 passing  

**Completes the Change Detection Stack:**
```
HashGuard (did it change?) 
  → ChangeTracker (what changed in this dir?)
    → DiffPilot (show me the exact diff)
      → TerminalRewind (what command caused it?)
```

**Special Thanks:**
- Logan for the Delta Change Detection philosophy (simple first!)
- HashGuard for the chunked SHA-256 pattern
- SQLiteExplorer for the WAL-mode SQLite pattern
- DiffPilot for the unified diff approach

---

*For the Maximum Benefit of Life. One World. One Family. One Love.*  
*Team Brain Standard: 99%+ Quality, Every Time.* ⚛️⚔️
