# ChangeTracker - Integration Examples
## 10 Copy-Paste-Ready Integration Patterns

**Tool:** ChangeTracker v1.0.0  
**Builder:** ATLAS (Team Brain)

---

## Table of Contents

1. [ChangeTracker + HashGuard (Change Stack)](#pattern-1-changetracker--hashguard)
2. [ChangeTracker + DiffPilot (Rich Rendering)](#pattern-2-changetracker--diffpilot)
3. [ChangeTracker + SynapseLink (Team Alerts)](#pattern-3-changetracker--synapselink)
4. [ChangeTracker + SessionMirror (Session Boundaries)](#pattern-4-changetracker--sessionmirror)
5. [ChangeTracker + AgentHealth (Health Signals)](#pattern-5-changetracker--agenthealth)
6. [ChangeTracker + TaskQueuePro (Task Tracking)](#pattern-6-changetracker--taskqueuepro)
7. [ChangeTracker + LogRotator (Log Monitoring)](#pattern-7-changetracker--logrotator)
8. [ChangeTracker + GitPulse (Full History)](#pattern-8-changetracker--gitpulse)
9. [Multi-Tool Change Detection Pipeline](#pattern-9-multi-tool-change-detection-pipeline)
10. [Full Team Brain Build Audit Stack](#pattern-10-full-team-brain-build-audit-stack)

---

## Pattern 1: ChangeTracker + HashGuard

**Use Case:** Combine for comprehensive file integrity monitoring.

**Why:** HashGuard verifies a specific critical file; ChangeTracker monitors the whole directory.

**Code:**

```python
import subprocess
from pathlib import Path
import json

def full_integrity_check(directory: str, critical_files: list) -> dict:
    """
    Combine ChangeTracker (directory) + HashGuard (critical files).
    
    Args:
        directory: Root directory to monitor
        critical_files: List of critical file paths for individual verification
    
    Returns:
        Dict with directory changes + critical file status
    """
    results = {"directory_changes": None, "critical_files": {}}
    
    # ChangeTracker: Directory-level check
    ct_result = subprocess.run(
        ["python", "changetracker.py", "diff", directory, "--output", "json"],
        capture_output=True, text=True
    )
    if ct_result.stdout:
        results["directory_changes"] = json.loads(ct_result.stdout)
    
    # HashGuard: Critical file verification
    for filepath in critical_files:
        hg_result = subprocess.run(
            ["python", "hashguard.py", "verify", filepath],
            capture_output=True, text=True
        )
        results["critical_files"][filepath] = {
            "verified": hg_result.returncode == 0,
            "output": hg_result.stdout.strip()
        }
    
    return results

# Usage
result = full_integrity_check(
    directory="./config",
    critical_files=["./config/production.json", "./config/secrets.json"]
)
total_changes = result["directory_changes"]["total_changes"]
print(f"Directory: {total_changes} changes")
for path, status in result["critical_files"].items():
    icon = "[OK]" if status["verified"] else "[X]"
    print(f"{icon} {path}")
```

**Result:** Complete integrity picture - directory overview + critical file verification.

---

## Pattern 2: ChangeTracker + DiffPilot

**Use Case:** Detect changes with ChangeTracker, render rich diffs with DiffPilot.

**Why:** ChangeTracker finds WHAT changed; DiffPilot shows HOW it changed with rich formatting.

**Code:**

```python
import json
import subprocess
from pathlib import Path

def detect_and_render_changes(directory: str) -> None:
    """
    Use ChangeTracker to detect changes, DiffPilot to render them richly.
    """
    # Step 1: Get change list from ChangeTracker
    ct_result = subprocess.run(
        ["python", "changetracker.py", "diff", directory, "--output", "json"],
        capture_output=True, text=True
    )
    
    if ct_result.returncode == 0:
        print("[OK] No changes detected")
        return
    
    if not ct_result.stdout:
        print("[X] Error getting changes")
        return
    
    changes = json.loads(ct_result.stdout)
    
    print(f"ChangeTracker found {changes['total_changes']} changes")
    print(f"Snapshot from: {changes['snapshot_time']}")
    print()
    
    # Step 2: For each modified file, use DiffPilot for rich rendering
    # Note: Requires file content from git or a copy
    for fc in changes["modified"]:
        print(f"Modified: {fc['rel_path']}")
        # If file is tracked by git, use git show
        git_result = subprocess.run(
            ["git", "show", f"HEAD:{fc['rel_path']}"],
            capture_output=True, text=True, cwd=directory
        )
        if git_result.returncode == 0:
            # Have old version from git, now run DiffPilot
            old_content = git_result.stdout
            # Write to temp file and run DiffPilot
            import tempfile, os
            with tempfile.NamedTemporaryFile(mode='w', suffix='.tmp', delete=False) as f:
                f.write(old_content)
                old_path = f.name
            try:
                dp_result = subprocess.run(
                    ["python", "diffpilot.py", "file", old_path,
                     str(Path(directory) / fc['rel_path'])],
                    capture_output=True, text=True
                )
                print(dp_result.stdout[:500])  # First 500 chars
            finally:
                os.unlink(old_path)
    
    for fc in changes["added"]:
        print(f"Added: {fc['rel_path']} ({fc['new_size']} bytes)")
    
    for fc in changes["removed"]:
        print(f"Removed: {fc['rel_path']}")

# Usage
detect_and_render_changes("./src")
```

**Result:** ChangeTracker's speed + DiffPilot's rich visual diffs combined.

---

## Pattern 3: ChangeTracker + SynapseLink

**Use Case:** Alert Team Brain when important directories change.

**Why:** Passive monitoring + active team notification = zero manual checking.

**Code:**

```python
import sys
from pathlib import Path

# Add tool paths
sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\ChangeTracker")
sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\SynapseLink")

from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer
from synapselink import quick_send


def monitor_and_alert(
    directory: str,
    recipients: str = "FORGE,LOGAN",
    alert_threshold: int = 1,
    label: str = ""
) -> bool:
    """
    Monitor directory and alert team if changes detected.
    
    Returns:
        True if changes found and alerted, False if clean
    """
    db = ChangeDB()
    root = Path(directory).resolve()
    
    result = db.load_latest(root)
    if result is None:
        # No baseline - create one silently
        records = Snapshot.capture(root)
        db.save_snapshot(root, records, label=label or "auto-baseline")
        return False
    
    old_files, snap_row = result
    current_records = Snapshot.capture(root)
    current_files = {r.rel_path: r for r in current_records}
    
    cs = compute_changeset(root, old_files, current_files, snap_row, show_diff=False)
    
    if cs.total_changes >= alert_threshold:
        summary = DiffRenderer.render_summary(cs)
        added_names = [fc.rel_path for fc in cs.added[:3]]
        removed_names = [fc.rel_path for fc in cs.removed[:3]]
        modified_names = [fc.rel_path for fc in cs.modified[:3]]
        
        detail = f"{summary}\n\n"
        if added_names:
            detail += f"Added: {', '.join(added_names)}"
            if len(cs.added) > 3:
                detail += f" (+{len(cs.added) - 3} more)"
            detail += "\n"
        if removed_names:
            detail += f"Removed: {', '.join(removed_names)}\n"
        if modified_names:
            detail += f"Modified: {', '.join(modified_names)}\n"
        
        priority = "HIGH" if cs.total_changes > 10 else "NORMAL"
        quick_send(recipients, f"[ChangeTracker] {root.name}/ changed",
                   detail, priority=priority)
        
        # Save new snapshot after alerting
        db.save_snapshot(root, current_records, label=f"post-alert")
        return True
    
    return False


# Usage - monitor multiple directories
directories = {
    "config": r"C:\myapp\config",
    "secrets": r"C:\myapp\secrets",
    "web_root": r"C:\inetpub\wwwroot",
}

for name, path in directories.items():
    changed = monitor_and_alert(path, alert_threshold=1)
    if changed:
        print(f"[!] Alerted team about changes in {name}")
    else:
        print(f"[OK] {name} unchanged")
```

**Result:** Team gets automatic notifications when monitored directories change.

---

## Pattern 4: ChangeTracker + SessionMirror

**Use Case:** Track filesystem changes during agent sessions.

**Why:** SessionMirror tracks conversation; ChangeTracker tracks what happened to files.

**Code:**

```python
import sys
from pathlib import Path
from contextlib import contextmanager

sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\ChangeTracker")

from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer


class SessionFileTracker:
    """Track filesystem changes during an agent session."""
    
    def __init__(self, root_dir: str, session_name: str = "session"):
        self.root = Path(root_dir).resolve()
        self.session_name = session_name
        self.db = ChangeDB()
        self.pre_snap_id = None
    
    def start(self) -> None:
        """Take pre-session snapshot."""
        records = Snapshot.capture(self.root)
        self.pre_snap_id = self.db.save_snapshot(
            self.root, records,
            label=f"pre-{self.session_name}"
        )
        print(f"[ChangeTracker] Session started: {len(records)} files tracked")
    
    def finish(self) -> dict:
        """Take post-session snapshot and return changes."""
        if self.pre_snap_id is None:
            raise RuntimeError("Call start() first")
        
        records = Snapshot.capture(self.root)
        self.db.save_snapshot(self.root, records,
                              label=f"post-{self.session_name}")
        
        # Load pre-session state
        old_files, snap_row = self.db.load_snapshot(self.pre_snap_id)
        current_files = {r.rel_path: r for r in records}
        
        cs = compute_changeset(self.root, old_files, current_files, snap_row,
                               show_diff=False)
        
        print(f"[ChangeTracker] Session ended: {cs.total_changes} file(s) changed")
        if cs.has_changes:
            print(DiffRenderer.render_summary(cs))
        
        return {
            "total_changes": cs.total_changes,
            "added": [fc.rel_path for fc in cs.added],
            "removed": [fc.rel_path for fc in cs.removed],
            "modified": [fc.rel_path for fc in cs.modified],
        }
    
    @contextmanager
    def track(self):
        """Context manager for automatic pre/post tracking."""
        self.start()
        try:
            yield self
        finally:
            self.finish()


# Usage with context manager
tracker = SessionFileTracker(
    root_dir=r"C:\Users\logan\OneDrive\Documents\AutoProjects",
    session_name="atlas-build-session"
)

with tracker.track():
    # Agent does work here...
    print("Working on tool build...")
    # Files get created, modified...

# Usage with manual control
tracker2 = SessionFileTracker("./myproject", "manual-session")
tracker2.start()
# ... do work ...
result = tracker2.finish()
print(f"Session created {len(result['added'])} new files")
```

**Result:** Every agent session has a complete filesystem audit trail.

---

## Pattern 5: ChangeTracker + AgentHealth

**Use Case:** Include filesystem activity in agent health metrics.

**Why:** Files created/changed is a concrete productivity signal for AgentHealth.

**Code:**

```python
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\ChangeTracker")
sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\AgentHealth")

from changetracker import Snapshot, ChangeDB, compute_changeset
from agenthealth import AgentHealth


def build_with_health_tracking(agent_name: str, tool_dir: str) -> dict:
    """Build a tool with health and filesystem tracking."""
    health = AgentHealth()
    db = ChangeDB()
    root = Path(tool_dir)
    
    # Start health session
    session_id = f"build-{tool_dir.split('/')[-1]}"
    health.start_session(agent_name, session_id=session_id)
    
    # Baseline snapshot
    records = Snapshot.capture(root)
    snap_id = db.save_snapshot(root, records, label="health-baseline")
    
    # Signal: session started, filesystem baseline taken
    health.heartbeat(agent_name, status="building",
                     metadata={"snapshot_id": snap_id, "files": len(records)})
    
    # ... do build work here ...
    
    # Post-build filesystem check
    result = db.load_latest(root)
    if result:
        old, snap_row = result
        current = {r.rel_path: r for r in Snapshot.capture(root)}
        cs = compute_changeset(root, old, current, snap_row, show_diff=False)
        
        # Report to AgentHealth
        health.heartbeat(agent_name, status="complete",
                         metadata={
                             "files_created": len(cs.added),
                             "files_modified": len(cs.modified),
                             "total_changes": cs.total_changes
                         })
        
        health.end_session(agent_name, session_id=session_id, status="success")
        
        return {
            "session_id": session_id,
            "files_created": len(cs.added),
            "files_modified": len(cs.modified)
        }
    
    return {}

# Usage
result = build_with_health_tracking("ATLAS", "./NewTool")
print(f"Build complete: {result}")
```

**Result:** AgentHealth includes quantitative filesystem productivity metrics.

---

## Pattern 6: ChangeTracker + TaskQueuePro

**Use Case:** Associate filesystem changes with specific tasks.

**Why:** Know which task created which files - full traceability.

**Code:**

```python
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\ChangeTracker")
sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\TaskQueuePro")

from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer
from taskqueuepro import TaskQueuePro


def execute_tracked_task(task_title: str, directory: str, work_fn, agent: str = "ATLAS"):
    """
    Execute a task with full filesystem tracking.
    
    Args:
        task_title: Human-readable task description
        directory: Directory to track
        work_fn: Callable that does the actual work
        agent: Agent executing the task
    """
    queue = TaskQueuePro()
    db = ChangeDB()
    root = Path(directory)
    
    # Create task in queue
    task_id = queue.create_task(task_title, agent=agent, priority=2)
    
    # Pre-task snapshot
    records = Snapshot.capture(root)
    snap_id = db.save_snapshot(root, records, label=f"pre-task-{task_id}")
    
    # Start task
    queue.start_task(task_id)
    
    try:
        # Execute the work
        work_result = work_fn()
        
        # Post-task filesystem report
        result = db.load_latest(root)
        old, snap_row = result
        current = {r.rel_path: r for r in Snapshot.capture(root)}
        cs = compute_changeset(root, old, current, snap_row, show_diff=False)
        
        # Complete task with filesystem metadata
        queue.complete_task(task_id, result={
            "output": str(work_result),
            "files_created": len(cs.added),
            "files_modified": len(cs.modified),
            "total_changes": cs.total_changes,
            "change_summary": DiffRenderer.render_summary(cs)
        })
        
        return {"success": True, "task_id": task_id, "changes": cs.total_changes}
        
    except Exception as e:
        queue.fail_task(task_id, error=str(e))
        return {"success": False, "task_id": task_id, "error": str(e)}


# Usage
def build_phase_4():
    # Create some files as part of a build phase
    Path("NewTool/main.py").write_text("# main script")
    Path("NewTool/test_main.py").write_text("# tests")
    return "Phase 4 complete"

result = execute_tracked_task(
    "Build NewTool Phase 4",
    "./NewTool",
    build_phase_4,
    agent="ATLAS"
)
print(f"Task {result['task_id']}: {result['changes']} file changes")
```

**Result:** Every task in TaskQueuePro has associated filesystem change metadata.

---

## Pattern 7: ChangeTracker + LogRotator

**Use Case:** Monitor log directories for unexpected changes.

**Why:** LogRotator manages lifecycle; ChangeTracker verifies no unauthorized log additions.

**Code:**

```python
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\ChangeTracker")

from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer


def pre_rotation_snapshot(log_dir: str) -> int:
    """Take snapshot before LogRotator runs."""
    db = ChangeDB()
    root = Path(log_dir)
    records = Snapshot.capture(root)
    snap_id = db.save_snapshot(root, records, label="pre-rotation")
    print(f"[ChangeTracker] Pre-rotation snapshot #{snap_id}: {len(records)} log files")
    return snap_id


def post_rotation_audit(log_dir: str) -> dict:
    """Audit log directory after LogRotator runs."""
    db = ChangeDB()
    root = Path(log_dir)
    
    result = db.load_latest(root)
    if not result:
        return {"error": "No pre-rotation snapshot found"}
    
    old, snap_row = result
    current = {r.rel_path: r for r in Snapshot.capture(root)}
    cs = compute_changeset(root, old, current, snap_row, show_diff=False)
    
    # Categorize changes
    rotated = [fc for fc in cs.added if ".gz" in fc.rel_path]
    unexpected = [fc for fc in cs.added if ".gz" not in fc.rel_path]
    
    report = {
        "rotated_files": len(rotated),
        "unexpected_additions": len(unexpected),
        "removed_files": len(cs.removed),
        "unexpected_names": [fc.rel_path for fc in unexpected]
    }
    
    if unexpected:
        print(f"[!] WARNING: {len(unexpected)} unexpected file additions in {log_dir}!")
        for fc in unexpected:
            print(f"  [!] {fc.rel_path}")
    else:
        print(f"[OK] Log rotation audit clean: {len(rotated)} files rotated")
    
    return report


# Usage: wrap around LogRotator
import subprocess

# Before rotation
pre_rotation_snapshot("/var/log/myapp")

# Run LogRotator
subprocess.run(["python", "logrotator.py", "rotate", "/var/log/myapp"])

# Audit after rotation
audit = post_rotation_audit("/var/log/myapp")
print(f"Audit: {audit}")
```

**Result:** Full audit trail of log rotations with detection of unexpected additions.

---

## Pattern 8: ChangeTracker + GitPulse

**Use Case:** Track both git-tracked and non-git-tracked changes.

**Why:** Git tracks code; ChangeTracker tracks config/data/build artifacts outside git.

**Code:**

```bash
#!/bin/bash
# full_project_audit.sh - Complete project change audit

PROJECT_DIR="$1"
cd "$PROJECT_DIR"

echo "=== GIT TRACKED CHANGES (via GitPulse) ==="
python /path/to/GitPulse/gitpulse.py status
echo ""

echo "=== FILESYSTEM CHANGES (via ChangeTracker) ==="
python /path/to/ChangeTracker/changetracker.py diff . --no-diff
echo ""

echo "=== NON-GIT FILES STATUS ==="
python /path/to/ChangeTracker/changetracker.py diff ./config
python /path/to/ChangeTracker/changetracker.py diff ./data
echo ""
```

```python
# Combined Python audit
import subprocess
import json

def full_project_audit(project_dir: str) -> dict:
    """Full project audit: git + filesystem."""
    
    # Git status via GitPulse
    git_result = subprocess.run(
        ["python", "gitpulse.py", "status", "--json"],
        cwd=project_dir, capture_output=True, text=True
    )
    
    # Filesystem changes via ChangeTracker
    ct_result = subprocess.run(
        ["python", "changetracker.py", "diff", project_dir, "--output", "json"],
        capture_output=True, text=True
    )
    
    return {
        "git_status": json.loads(git_result.stdout) if git_result.stdout else {},
        "filesystem_changes": json.loads(ct_result.stdout) if ct_result.stdout else {},
        "has_git_changes": git_result.returncode != 0,
        "has_fs_changes": ct_result.returncode == 1,
    }
```

**Result:** Complete picture of project state — git-tracked and filesystem-level.

---

## Pattern 9: Multi-Tool Change Detection Pipeline

**Use Case:** Full change detection pipeline for CI/CD.

**Why:** Comprehensive pre-deploy verification using the Change Detection Stack.

**Code:**

```python
import subprocess
import json
import sys

def pre_deploy_check(app_dir: str, config_dir: str) -> tuple[bool, list]:
    """
    Full change detection pipeline before deployment.
    
    Returns:
        (is_safe_to_deploy, list_of_warnings)
    """
    warnings = []
    
    # 1. ChangeTracker: Directory-level check
    ct = subprocess.run(
        ["python", "changetracker.py", "diff", config_dir, "--output", "json"],
        capture_output=True, text=True
    )
    if ct.returncode == 1:
        changes = json.loads(ct.stdout)
        warnings.append(f"CONFIG CHANGED: {changes['total_changes']} file(s)")
        for fc in changes["modified"]:
            warnings.append(f"  Modified: {fc['rel_path']}")
    
    # 2. HashGuard: Critical file verification
    critical_files = [f"{config_dir}/production.json", f"{config_dir}/database.json"]
    for cf in critical_files:
        hg = subprocess.run(
            ["python", "hashguard.py", "verify", cf],
            capture_output=True, text=True
        )
        if hg.returncode != 0:
            warnings.append(f"INTEGRITY FAILED: {cf}")
    
    # 3. ChangeTracker: App code check
    ct_app = subprocess.run(
        ["python", "changetracker.py", "status", app_dir],
        capture_output=True, text=True
    )
    if ct_app.returncode == 1:
        warnings.append(f"APP CODE: Changes detected in {app_dir}")
    
    is_safe = len(warnings) == 0
    return is_safe, warnings


# Usage in CI/CD
safe, warnings = pre_deploy_check(
    app_dir="./src",
    config_dir="./config"
)

if safe:
    print("[OK] All clear - safe to deploy")
else:
    print(f"[!] {len(warnings)} issue(s) found:")
    for w in warnings:
        print(f"  {w}")
    sys.exit(1)
```

**Result:** Automated pre-deploy safety check using the full change detection stack.

---

## Pattern 10: Full Team Brain Build Audit Stack

**Use Case:** Complete ATLAS build session with all monitoring integrated.

**Why:** Full production-grade build tracing for Team Brain tool creation.

**Code:**

```python
"""
Full Team Brain Build Audit Stack
Combines: ChangeTracker + AgentHealth + TaskQueuePro + SynapseLink
For: ATLAS build sessions
"""
import sys
from pathlib import Path

# Add all tool paths
for tool in ["ChangeTracker", "AgentHealth", "TaskQueuePro", "SynapseLink"]:
    sys.path.insert(0, str(Path(r"C:\Users\logan\OneDrive\Documents\AutoProjects") / tool))

from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer
from agenthealth import AgentHealth
from taskqueuepro import TaskQueuePro
from synapselink import quick_send


class ATLASBuildSession:
    """Full-stack monitoring for ATLAS tool builds."""
    
    def __init__(self, tool_name: str):
        self.tool_name = tool_name
        self.tool_dir = Path(r"C:\Users\logan\OneDrive\Documents\AutoProjects") / tool_name
        self.db = ChangeDB()
        self.health = AgentHealth()
        self.queue = TaskQueuePro()
        self.task_id = None
        self.snap_id = None
    
    def start(self):
        """Initialize monitoring stack."""
        # Health
        self.health.start_session("ATLAS", session_id=f"build-{self.tool_name}")
        
        # Task queue
        self.task_id = self.queue.create_task(
            f"Build {self.tool_name}", agent="ATLAS", priority=1
        )
        self.queue.start_task(self.task_id)
        
        # Filesystem baseline
        self.tool_dir.mkdir(parents=True, exist_ok=True)
        records = Snapshot.capture(self.tool_dir)
        self.snap_id = self.db.save_snapshot(
            self.tool_dir, records, label=f"build-start-{self.tool_name}"
        )
        
        print(f"[ChangeTracker] Build session started: {self.tool_name}")
        print(f"[AgentHealth] Health session: build-{self.tool_name}")
        print(f"[TaskQueuePro] Task #{self.task_id} created")
    
    def checkpoint(self, phase: str):
        """Mark a build phase checkpoint."""
        records = Snapshot.capture(self.tool_dir)
        snap_id = self.db.save_snapshot(
            self.tool_dir, records, label=f"phase-{phase}"
        )
        
        result = self.db.load_nth(self.tool_dir, n=2)
        if result:
            old, snap_row = result
            current = {r.rel_path: r for r in records}
            cs = compute_changeset(self.tool_dir, old, current, snap_row,
                                   show_diff=False)
            self.health.heartbeat("ATLAS", status=f"phase-{phase}",
                                  metadata={"changes": cs.total_changes})
            print(f"[Phase {phase}] {DiffRenderer.render_summary(cs)}")
    
    def complete(self, quality_score: int = 99):
        """Finalize build session and announce."""
        # Final filesystem diff
        result = self.db.load_snapshot(self.snap_id)
        old, snap_row = result
        current_records = Snapshot.capture(self.tool_dir)
        current = {r.rel_path: r for r in current_records}
        cs = compute_changeset(self.tool_dir, old, current, snap_row, show_diff=False)
        
        # Complete health + task
        self.health.end_session("ATLAS", session_id=f"build-{self.tool_name}",
                                status="success")
        self.queue.complete_task(self.task_id, result={
            "tool": self.tool_name,
            "quality_score": quality_score,
            "files_created": len(cs.added),
            "total_changes": cs.total_changes
        })
        
        # Announce to team
        quick_send(
            "FORGE,CLIO",
            f"[ATLAS] {self.tool_name} Complete!",
            f"Quality: {quality_score}/100\n"
            f"Files created: {len(cs.added)}\n"
            f"Changes: {cs.total_changes}\n"
            f"GitHub: https://github.com/DonkRonk17/{self.tool_name}",
            priority="NORMAL"
        )
        
        print(f"[OK] Build complete: {self.tool_name} ({quality_score}/100)")
        print(DiffRenderer.render_summary(cs))


# Usage - wrap your entire build session
session = ATLASBuildSession("MyNewTool")
session.start()

# Phase 1-3: Planning
session.checkpoint("planning")

# Phase 4: Implementation
# ... write code ...
session.checkpoint("implementation")

# Phase 5: Testing
# ... run tests ...
session.checkpoint("testing")

# Phase 9: Deployment
session.complete(quality_score=99)
```

**Result:** Every ATLAS build has complete monitoring: health, task tracking, filesystem audit, team announcement.

---

## Troubleshooting Integrations

### Import path issues:
```python
import sys
from pathlib import Path
# Add ChangeTracker to path
sys.path.insert(0, str(Path.home() / "OneDrive/Documents/AutoProjects/ChangeTracker"))
from changetracker import ChangeDB, Snapshot
```

### Database collision (multiple tools using same directory):
```python
# Use tool-specific database paths to avoid collision
from changetracker import ChangeDB
from pathlib import Path

db = ChangeDB(db_path=Path.home() / ".changetracker" / "tool-specific.db")
```

### Handling missing snapshots gracefully:
```python
from changetracker import ChangeDB
from pathlib import Path

db = ChangeDB()
root = Path("./mydir")
result = db.load_latest(root)
if result is None:
    # Auto-create baseline
    from changetracker import Snapshot
    records = Snapshot.capture(root)
    snap_id = db.save_snapshot(root, records, label="auto-baseline")
    print(f"Created baseline snapshot #{snap_id}")
else:
    old_files, snap_row = result
    # ... continue with diff
```

---

**Last Updated:** March 9, 2026  
**Builder:** ATLAS (Team Brain)  
**For:** Logan Smith / Metaphy LLC
