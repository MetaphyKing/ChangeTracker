# ChangeTracker - Usage Examples
## 12 Working Examples with Expected Output

**Tool:** ChangeTracker v1.0.0  
**Builder:** ATLAS (Team Brain)

---

## Table of Contents

1. [First Snapshot + Diff Workflow](#example-1-first-snapshot--diff-workflow)
2. [Labeling Snapshots for Release Tracking](#example-2-labeling-snapshots-for-release-tracking)
3. [JSON Output for Scripting](#example-3-json-output-for-scripting)
4. [Watch Mode with Auto-Snapshots](#example-4-watch-mode-with-auto-snapshots)
5. [Multi-Directory Tracking](#example-5-multi-directory-tracking)
6. [Historical Comparison (N Snapshots Ago)](#example-6-historical-comparison-n-snapshots-ago)
7. [CI/CD Pipeline Integration](#example-7-cicd-pipeline-integration)
8. [Security Monitoring Workflow](#example-8-security-monitoring-workflow)
9. [Python API Usage](#example-9-python-api-usage)
10. [Cleaning Up Old Snapshots](#example-10-cleaning-up-old-snapshots)
11. [Excluding Custom Directories](#example-11-excluding-custom-directories)
12. [Binary File Handling](#example-12-binary-file-handling)

---

## Example 1: First Snapshot + Diff Workflow

**Scenario:** You're starting a new debugging session and want to track what you change.

**Setup:**
```bash
mkdir myproject && cd myproject
echo "# My Project" > README.md
echo "print('hello')" > main.py
```

**Step 1: Take a snapshot**
```bash
python changetracker.py snapshot .
```

**Expected Output:**
```
Scanning /home/user/myproject ...
[OK] Snapshot #1 saved: 2 files
```

**Step 2: Make some changes**
```bash
echo "print('world')" >> main.py
echo "# New doc" > docs.md
```

**Step 3: See what changed**
```bash
python changetracker.py diff .
```

**Expected Output:**
```
========================================================================
ChangeTracker Diff Report
Directory : /home/user/myproject
Snapshot  : #1 (2026-03-09T10:00:00Z)
Compared  : 2026-03-09T10:05:00Z
========================================================================
Changes   : +1 added  -0 removed  ~1 modified
------------------------------------------------------------------------

[+] ADDED (1 file(s)):
  + docs.md  (11 B)

[~] MODIFIED (1 file(s)):
  ~ main.py  (17 B -> 34 B)
    checksum: 9f87f3a2b1c0... -> 4e2d1c9b8a7f...

========================================================================
```

**What You Learned:**
- `snapshot` captures a baseline instantly
- `diff` shows exactly what changed since the baseline
- Added and modified files are clearly distinguished

---

## Example 2: Labeling Snapshots for Release Tracking

**Scenario:** You want to track changes between software releases.

**Before release 1.0:**
```bash
python changetracker.py snapshot ./src --label "release-1.0"
```

**Expected Output:**
```
Scanning /home/user/src ...
[OK] Snapshot #2 saved: 45 files label="release-1.0"
```

**Some development later...**

**Before release 1.1:**
```bash
python changetracker.py snapshot ./src --label "release-1.1"
```

**Diff between releases:**
```bash
python changetracker.py diff ./src --from 2  # 2nd-most-recent = release-1.0
```

**Expected Output:**
```
========================================================================
ChangeTracker Diff Report
Directory : /home/user/src
Snapshot  : #2 (2026-03-01T00:00:00Z)
Compared  : 2026-03-09T00:00:00Z
========================================================================
Changes   : +3 added  -1 removed  ~8 modified
------------------------------------------------------------------------
[+] ADDED (3 file(s)):
  + auth/oauth.py  (4 KB)
  + tests/test_oauth.py  (2 KB)
  + utils/validators.py  (1 KB)
[...etc]
========================================================================
```

**History view:**
```bash
python changetracker.py history ./src
```

**Expected Output:**
```
Snapshots for: /home/user/src
     #      ID  Taken At               Files        Age  Label
------------------------------------------------------------------------
     1       3  2026-03-09T00:00:00Z      48         now  release-1.1
     2       2  2026-03-01T00:00:00Z      45        8d ago  release-1.0
     3       1  2026-02-15T00:00:00Z      40       22d ago  initial
```

---

## Example 3: JSON Output for Scripting

**Scenario:** You want to process change data programmatically.

```bash
python changetracker.py diff ./config --output json
```

**Expected Output:**
```json
{
  "root_dir": "/home/user/config",
  "snapshot_id": 1,
  "snapshot_time": "2026-03-09T10:00:00Z",
  "current_time": "2026-03-09T11:00:00Z",
  "total_changes": 2,
  "added": [],
  "removed": [],
  "modified": [
    {
      "rel_path": "app.json",
      "change_type": "modified",
      "old_checksum": "8a3f2c1b9d4e...",
      "new_checksum": "2d7a1b4c8f3e...",
      "old_size": 1024,
      "new_size": 1100,
      "has_diff": true
    },
    {
      "rel_path": "database.json",
      "change_type": "modified",
      "old_checksum": "a1b2c3d4e5f6...",
      "new_checksum": "f6e5d4c3b2a1...",
      "old_size": 512,
      "new_size": 520,
      "has_diff": true
    }
  ]
}
```

**Parse with Python:**
```bash
python changetracker.py diff ./config --output json | python -c "
import json, sys
data = json.load(sys.stdin)
print(f'Total changes: {data[\"total_changes\"]}')
for f in data['modified']:
    print(f'Modified: {f[\"rel_path\"]}')
"
```

**Expected Output:**
```
Total changes: 2
Modified: app.json
Modified: database.json
```

---

## Example 4: Watch Mode with Auto-Snapshots

**Scenario:** You're actively working and want real-time notifications.

```bash
python changetracker.py watch ./src --interval 3 --snap-changes
```

**Expected Output (live):**
```
Watching /home/user/src every 3s ... (Ctrl+C to stop)

[14:23:15] [!] +1 added since snapshot #1 (2026-03-09T14:22:00Z)
  + src/new_module.py
  [OK] Auto-snapshot #3 saved

[14:24:02] [!] ~1 modified since snapshot #3 (2026-03-09T14:23:15Z)
  ~ src/main.py
  [OK] Auto-snapshot #4 saved
```

**Press Ctrl+C to stop:**
```
Watch stopped.
```

---

## Example 5: Multi-Directory Tracking

**Scenario:** Track multiple directories independently.

```bash
# Snapshot several directories
python changetracker.py snapshot ./src --label "src-baseline"
python changetracker.py snapshot ./config --label "config-baseline"
python changetracker.py snapshot ./docs --label "docs-baseline"

# Check status of all at once
for dir in src config docs; do
    python changetracker.py status ./$dir
done
```

**Expected Output:**
```
[OK] src/ | Last snapshot: 5m ago | 45 files | 0 change(s) | 1 snapshot(s) total
[!] config/ | Last snapshot: 5m ago | 8 files | 1 change(s) | 1 snapshot(s) total
  ~1 modified
[OK] docs/ | Last snapshot: 5m ago | 12 files | 0 change(s) | 1 snapshot(s) total
```

---

## Example 6: Historical Comparison (N Snapshots Ago)

**Scenario:** Something broke two days ago. Compare against a known-good state.

```bash
# Check history
python changetracker.py history ./app
```

**Expected Output:**
```
Snapshots for: /home/user/app
     #      ID  Taken At               Files        Age  Label
------------------------------------------------------------------------
     1       5  2026-03-09T09:00:00Z     142         6h ago  today-morning
     2       4  2026-03-08T09:00:00Z     140      1d ago  yesterday
     3       3  2026-03-07T09:00:00Z     138      2d ago  two-days-ago
     4       2  2026-03-06T09:00:00Z     135      3d ago  three-days-ago
     5       1  2026-03-05T09:00:00Z     130      4d ago  initial
```

**Compare against 3 days ago (4th most recent):**
```bash
python changetracker.py diff ./app --from 4
```

**Expected Output:**
```
========================================================================
ChangeTracker Diff Report
Directory : /home/user/app
Snapshot  : #2 (2026-03-06T09:00:00Z)
Compared  : 2026-03-09T15:00:00Z
========================================================================
Changes   : +12 added  -5 removed  ~18 modified
...
```

---

## Example 7: CI/CD Pipeline Integration

**Scenario:** Prevent deploy if config files changed unexpectedly.

```bash
#!/bin/bash
# deploy.sh

echo "Checking for unexpected config changes..."
python changetracker.py diff ./config --output summary

if [ $? -eq 1 ]; then
    echo "ERROR: Config changed since last snapshot!"
    echo "Please review changes and re-snapshot if intentional."
    python changetracker.py diff ./config
    exit 1
fi

echo "Config clean - proceeding with deploy..."
# Deploy steps here...

# Post-deploy snapshot
python changetracker.py snapshot ./config --label "post-deploy-$(date +%Y%m%d)"
```

**Expected Output (clean):**
```
Checking for unexpected config changes...
[OK] No changes since snapshot #3 (2026-03-09T08:00:00Z)
Config clean - proceeding with deploy...
```

**Expected Output (changes found):**
```
Checking for unexpected config changes...
[!] ~1 modified since snapshot #3 (2026-03-09T08:00:00Z)
ERROR: Config changed since last snapshot!
...
```

---

## Example 8: Security Monitoring Workflow

**Scenario:** Monitor web root for unauthorized file changes.

**Initial baseline:**
```bash
python changetracker.py snapshot /var/www/html --label "security-baseline-$(date +%Y%m%d)"
```

**Monitoring script (run via cron every 15 minutes):**
```bash
#!/bin/bash
# check_webroot.sh

result=$(python changetracker.py diff /var/www/html --output summary 2>&1)
exit_code=$?

if [ $exit_code -eq 1 ]; then
    echo "SECURITY ALERT: $(date)" >> /var/log/changetracker.log
    echo "$result" >> /var/log/changetracker.log
    python changetracker.py diff /var/www/html >> /var/log/changetracker.log
    
    # Alert admin (optional)
    # mail -s "Web Root Changed!" admin@example.com <<< "$result"
    
    # Save snapshot of the changed state
    python changetracker.py snapshot /var/www/html --label "security-incident-$(date +%s)"
fi
```

---

## Example 9: Python API Usage

**Scenario:** Build a custom change monitoring script.

```python
#!/usr/bin/env python3
"""Custom change monitor using ChangeTracker API."""
import sys
from pathlib import Path
sys.path.insert(0, "/path/to/ChangeTracker")

from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer

def monitor_directory(dir_path: str, label: str = "") -> dict:
    """Take snapshot, diff, return summary dict."""
    root = Path(dir_path).resolve()
    db = ChangeDB()
    
    # Check for existing snapshot
    result = db.load_latest(root)
    
    if result is None:
        # No previous snapshot - create baseline
        records = Snapshot.capture(root)
        snap_id = db.save_snapshot(root, records, label=f"baseline-{label}")
        print(f"Created baseline snapshot #{snap_id}: {len(records)} files")
        return {"baseline_created": True, "files": len(records)}
    
    # Diff against previous snapshot
    old_files, snap_row = result
    current_records = Snapshot.capture(root)
    current_files = {r.rel_path: r for r in current_records}
    
    cs = compute_changeset(root, old_files, current_files, snap_row, show_diff=False)
    
    return {
        "has_changes": cs.has_changes,
        "added": len(cs.added),
        "removed": len(cs.removed),
        "modified": len(cs.modified),
        "total": cs.total_changes,
        "summary": DiffRenderer.render_summary(cs),
        "files_added": [fc.rel_path for fc in cs.added],
        "files_removed": [fc.rel_path for fc in cs.removed],
        "files_modified": [fc.rel_path for fc in cs.modified],
    }

# Usage
result = monitor_directory("./myproject")
print(result)
```

**Expected Output (changes found):**
```python
{
    'has_changes': True,
    'added': 2,
    'removed': 0,
    'modified': 3,
    'total': 5,
    'summary': '[!] +2 added, ~3 modified since snapshot #1 (2026-03-09T10:00:00Z)',
    'files_added': ['new_feature.py', 'tests/test_new.py'],
    'files_removed': [],
    'files_modified': ['main.py', 'config.json', 'README.md']
}
```

---

## Example 10: Cleaning Up Old Snapshots

**Scenario:** You've been snapshotting for weeks and the database is growing.

**Check current snapshot count:**
```bash
python changetracker.py history ./src --limit 100
```

**Expected Output:**
```
Snapshots for: /home/user/src
     #      ID  Taken At               Files        Age  Label
------------------------------------------------------------------------
     1      52  2026-03-09T14:00:00Z     145         now  morning-check
     2      51  2026-03-09T10:00:00Z     145        4h ago
     3      50  2026-03-08T14:00:00Z     143       1d ago
    ...
    52       1  2026-02-15T09:00:00Z     120      22d ago  initial
```

**Keep only last 10 snapshots:**
```bash
python changetracker.py clean ./src --keep 10
```

**Expected Output:**
```
[OK] Deleted 42 old snapshot(s), kept 10 most recent
```

**Verify:**
```bash
python changetracker.py history ./src --limit 100
```

**Expected Output:**
```
Snapshots for: /home/user/src
     #      ID  Taken At               Files        Age  Label
------------------------------------------------------------------------
     1      52  2026-03-09T14:00:00Z     145         now  morning-check
    ...
    10      43  2026-03-07T09:00:00Z     141      2d ago
```

---

## Example 11: Excluding Custom Directories

**Scenario:** Your project has build artifacts you don't want to track.

**Without exclusions (too many files):**
```bash
python changetracker.py snapshot ./webapp
# Scanning ... (includes node_modules - thousands of files!)
```

**With custom exclusions:**
```bash
python changetracker.py snapshot ./webapp \
    --exclude dist \
    --exclude build \
    --exclude ".next" \
    --exclude coverage
```

**Expected Output:**
```
Scanning /home/user/webapp ...
[OK] Snapshot #1 saved: 127 files
```

**Note:** `.git`, `node_modules`, and `__pycache__` are excluded automatically.

---

## Example 12: Binary File Handling

**Scenario:** Your project contains binary files (images, compiled files, databases).

**Setup:**
```bash
# Create a project with mixed file types
cp photo.jpg ./project/
echo "code here" > ./project/app.py
```

**Snapshot:**
```bash
python changetracker.py snapshot ./project
```

**Expected Output:**
```
Scanning /home/user/project ...
[OK] Snapshot #1 saved: 2 files
```

**Modify binary file:**
```bash
# Add some bytes to the image (simulate modification)
echo "extra" >> ./project/photo.jpg
```

**Diff:**
```bash
python changetracker.py diff ./project
```

**Expected Output:**
```
========================================================================
ChangeTracker Diff Report
Directory : /home/user/project
Snapshot  : #1 (2026-03-09T10:00:00Z)
Compared  : 2026-03-09T10:15:00Z
========================================================================
Changes   : +0 added  -0 removed  ~1 modified
------------------------------------------------------------------------

[~] MODIFIED (1 file(s)):
  ~ photo.jpg  (45 KB -> 46 KB)
    checksum: 9a3f2c1b4d5e... -> 2b7a8c3d1e6f...
    (binary file - content diff skipped)

========================================================================
```

**What You Learned:**
- Binary files ARE tracked for existence and checksum changes
- Content diffs are skipped for binary files (shows "binary file - content diff skipped")
- Size change is still reported

---

## Quick Reference

```bash
# Most common workflow
changetracker snapshot <dir>       # Baseline
# ... make changes ...
changetracker diff <dir>           # See what changed

# One-line check
changetracker status <dir>

# Watch live
changetracker watch <dir>

# History
changetracker history <dir>

# Cleanup
changetracker clean <dir> --keep 5
```

---

**Builder:** ATLAS (Team Brain)  
**For:** Logan Smith / Metaphy LLC
