# ChangeTracker - Integration Plan
## Phase 7 Deliverable | Build Protocol V1

**Tool:** ChangeTracker v1.0.0  
**Builder:** ATLAS (Team Brain)  
**Date:** March 9, 2026  

---

## Integration Goals

ChangeTracker integrates with the Team Brain ecosystem to provide the "what changed in this directory?" answer that no existing tool provides. This document outlines how each agent uses it and how it works with existing Team Brain tools.

---

## BCH Integration

ChangeTracker is a local filesystem tool and does not require direct BCH integration in v1.0. However, it can be wrapped as a BCH command:

**Proposed BCH commands (v1.1):**
```
@ct snapshot <dir>    -> changetracker snapshot <dir>
@ct diff <dir>        -> changetracker diff <dir>
@ct status <dir>      -> changetracker status <dir>
```

Implementation: Add ChangeTracker as a subprocess wrapper in BCH's tool dispatch layer. Not in scope for v1.0.

---

## AI Agent Integration Matrix

| Agent | Primary Use Case | Integration Method | Priority |
|-------|-----------------|-------------------|----------|
| **ATLAS** | Track what each tool build changes | Python API / CLI | HIGH |
| **FORGE** | Audit config/spec file changes before review | CLI | HIGH |
| **CLIO** | Watch Linux build directories | CLI | MEDIUM |
| **NEXUS** | Cross-platform change tracking | CLI | MEDIUM |
| **BOLT** | Cost-free file monitoring | CLI | LOW |

---

## Agent-Specific Workflows

### ATLAS (Implementation Lead / Builder)

**Primary Use Case:** Track file changes during tool builds.

Every tool build involves creating, modifying, and deleting files. ChangeTracker lets ATLAS answer "what did I actually create/change during this build session?" quickly.

**Integration Steps:**
1. Snapshot target directory before starting a tool build phase
2. Build the tool
3. Diff to see exactly what was created/changed
4. Include diff summary in BUILD_REPORT.md

**Example Workflow:**
```python
from pathlib import Path
from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer

db = ChangeDB()
root = Path("C:/Users/logan/OneDrive/Documents/AutoProjects/NewTool")

# Phase 4 start
records = Snapshot.capture(root)
db.save_snapshot(root, records, label="phase4-start")

# Build implementation...

# Phase 4 end - what did we create?
result = db.load_latest(root)
old, snap_row = result
current = {r.rel_path: r for r in Snapshot.capture(root)}
cs = compute_changeset(root, old, current, snap_row, show_diff=False)
print(f"Phase 4 created: {cs.total_changes} files")
print(DiffRenderer.render_summary(cs))
```

**Add to Build Protocol V1:**
```bash
# At start of Phase 4 (Implementation):
changetracker snapshot . --label "phase4-start"

# At end of Phase 4:
changetracker diff . --output summary
```

---

### FORGE (Orchestrator / Reviewer)

**Primary Use Case:** Verify spec and config files haven't drifted before review sessions.

**Integration Steps:**
1. Snapshot tool spec directories
2. Compare before/after spec reviews
3. Track which specifications have been finalized vs. pending

**Example Workflow:**
```bash
# Before review session
changetracker snapshot D:\BEACON_HQ\SPECS --label "pre-review"

# Review session happens...

# After review: What was finalized?
changetracker diff D:\BEACON_HQ\SPECS

# Check status quickly
changetracker status D:\BEACON_HQ\SPECS
```

---

### CLIO (Linux / Ubuntu Agent)

**Primary Use Case:** Watch Linux build directories and system config files.

**Linux Installation:**
```bash
git clone https://github.com/DonkRonk17/ChangeTracker.git
cd ChangeTracker
python3 changetracker.py --version
```

**Example Workflow:**
```bash
# Monitor build output directory
changetracker snapshot /var/www/html --label "deploy-baseline"

# Watch for unauthorized changes
changetracker watch /etc/nginx --interval 30

# Post-build audit
changetracker diff /opt/myapp/config
```

**Cron-based monitoring:**
```bash
# /etc/cron.d/changetracker
*/15 * * * * user /path/to/changetracker.py diff /etc/app --output summary >> /var/log/changetracker.log 2>&1
```

---

### NEXUS (Multi-Platform Agent)

**Primary Use Case:** Cross-platform file change tracking across Windows/Linux/macOS.

**Cross-Platform Notes:**
- ChangeTracker stores all paths as POSIX (forward-slash)
- Works identically on Windows PowerShell and Linux bash
- Database location: `~/.changetracker/tracker.db` on all platforms

**Example Workflow:**
```python
# Works on Windows, Linux, macOS
from pathlib import Path
from changetracker import Snapshot, ChangeDB

db = ChangeDB()
root = Path.home() / "Projects" / "MyApp"

records = Snapshot.capture(root)
snap_id = db.save_snapshot(root, records, label="cross-platform-snapshot")
print(f"Snapshot taken on {__import__('platform').system()}: {snap_id}")
```

---

### BOLT (Free Executor - Cline/Grok)

**Primary Use Case:** Zero-cost file monitoring for repetitive tasks.

**Cost Consideration:** ChangeTracker has zero API costs (pure local Python), making it ideal for BOLT's cost-free execution model.

**Example Workflow:**
```bash
# BOLT can run batch monitoring without any API cost
for dir in src config docs tests; do
    python changetracker.py status ./$dir
done
```

---

## Integration with Other Team Brain Tools

### With HashGuard
**Relationship:** Complementary
- HashGuard: "Did THIS SPECIFIC FILE change?" (on-demand, single file)
- ChangeTracker: "What changed in THIS DIRECTORY?" (continuous, historical)

**Integration Pattern:**
```python
# Use HashGuard for targeted file verification
# Use ChangeTracker for directory-level auditing

# Example: CI/CD pipeline
import subprocess

# ChangeTracker for directory-level check
result = subprocess.run(
    ["python", "changetracker.py", "diff", "./config", "--output", "json"],
    capture_output=True, text=True
)
# HashGuard for specific critical file
hashguard_result = subprocess.run(
    ["python", "hashguard.py", "verify", "./config/production.json"],
    capture_output=True, text=True
)
```

### With DiffPilot
**Relationship:** Complementary - different scope
- ChangeTracker: "What changed in this DIR?" (directory, historical)
- DiffPilot: "Show exact diff of THESE TWO FILES" (explicit files, rich rendering)

**Integration Pattern:**
```python
# ChangeTracker detects change, DiffPilot renders it richly
from changetracker import Snapshot, ChangeDB, compute_changeset

result = db.load_latest(root)
old, snap_row = result
current_files = {r.rel_path: r for r in Snapshot.capture(root)}
cs = compute_changeset(root, old, current_files, snap_row)

# For each modified file, run DiffPilot for rich output
import subprocess
for fc in cs.modified:
    # Note: This requires storing old file content (not in CT v1.0)
    # In v1.1: Use CT's snapshot content + DiffPilot
    print(f"Modified: {fc.rel_path}")
```

### With SessionMirror
**Relationship:** Complementary - agent session boundaries
- SessionMirror: Captures agent session state (in-memory, conversation)
- ChangeTracker: Captures filesystem state (on-disk files)

**Integration Pattern:**
```python
from changetracker import Snapshot, ChangeDB

db = ChangeDB()
root = Path("./project")

# Before agent session
pre_records = Snapshot.capture(root)
pre_snap_id = db.save_snapshot(root, pre_records, label="pre-agent-session")

# Run agent session...

# After agent session
post_records = Snapshot.capture(root)
post_snap_id = db.save_snapshot(root, post_records, label="post-agent-session")

# Show what agent did to filesystem
result = db.load_nth(root, n=2)  # Load pre-session snapshot
old, snap_row = result
current = {r.rel_path: r for r in post_records}
cs = compute_changeset(root, old, current, snap_row)
print(f"Agent session filesystem impact: {cs.total_changes} changes")
```

### With SynapseLink
**Relationship:** Notification layer
- ChangeTracker detects changes
- SynapseLink broadcasts alerts to Team Brain

**Integration Pattern:**
```python
from synapselink import quick_send
from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer
from pathlib import Path

def check_and_alert(root_path: str, threshold: int = 1):
    db = ChangeDB()
    root = Path(root_path)
    result = db.load_latest(root)
    if not result:
        return
    
    old, snap_row = result
    current = {r.rel_path: r for r in Snapshot.capture(root)}
    cs = compute_changeset(root, old, current, snap_row, show_diff=False)
    
    if cs.total_changes >= threshold:
        quick_send(
            "FORGE,LOGAN",
            f"ChangeTracker Alert: {root.name}",
            f"{DiffRenderer.render_summary(cs)}\n"
            f"Added: {', '.join(fc.rel_path for fc in cs.added[:5])}\n"
            f"Modified: {', '.join(fc.rel_path for fc in cs.modified[:5])}",
            priority="HIGH" if cs.total_changes > 5 else "NORMAL"
        )
```

### With LogRotator
**Relationship:** Monitoring log files
- LogRotator manages log file lifecycle
- ChangeTracker watches for unexpected log changes

**Integration Pattern:**
```bash
# Watch for unexpected additions to log directory
changetracker snapshot /var/log/myapp --label "log-baseline"

# After LogRotator runs, check what changed
changetracker diff /var/log/myapp --output summary
```

### With AgentHealth
**Relationship:** Filesystem activity as health signal
- AgentHealth monitors agent performance
- ChangeTracker provides filesystem activity metric

**Integration Pattern:**
```python
from agenthealth import AgentHealth
from changetracker import Snapshot, ChangeDB, compute_changeset
from pathlib import Path

health = AgentHealth()
db = ChangeDB()

# Before build phase
health.heartbeat("ATLAS", status="building")
db.save_snapshot(Path("."), Snapshot.capture(Path(".")), label="phase-start")

# Build...

# After build phase
result = db.load_latest(Path("."))
old, snap = result
current = {r.rel_path: r for r in Snapshot.capture(Path("."))}
cs = compute_changeset(Path("."), old, current, snap)

health.heartbeat("ATLAS", status="complete", 
                 metadata={"files_created": cs.total_changes})
```

### With TaskQueuePro
**Relationship:** Track files changed per task

**Integration Pattern:**
```python
from taskqueuepro import TaskQueuePro
from changetracker import Snapshot, ChangeDB, compute_changeset, DiffRenderer
from pathlib import Path

queue = TaskQueuePro()
db = ChangeDB()

task_id = queue.create_task("Build ToolXYZ", agent="ATLAS")
queue.start_task(task_id)

root = Path("./ToolXYZ")
db.save_snapshot(root, Snapshot.capture(root), label=f"task-{task_id}-start")

# Do work...

result = db.load_latest(root)
old, snap = result
current = {r.rel_path: r for r in Snapshot.capture(root)}
cs = compute_changeset(root, old, current, snap)

queue.complete_task(task_id, result={
    "files_changed": cs.total_changes,
    "summary": DiffRenderer.render_summary(cs)
})
```

---

## Adoption Roadmap

### Phase 1: Core Adoption (Week 1)
- All agents aware of ChangeTracker
- ATLAS integrates into Build Protocol V1 workflow
- FORGE uses for spec review auditing

### Phase 2: Integration (Week 2-3)
- SynapseLink alerts for critical directories
- SessionMirror integration for agent session boundaries
- Automated status checks in CI/CD pipelines

### Phase 3: Optimization (Week 4+)
- BCH command wrapper (v1.1)
- Content storage for DiffPilot integration (v1.1)
- Performance optimizations for very large directories

---

## Success Metrics

| Metric | Target |
|--------|--------|
| ATLAS uses per build session | 3-5 snapshots |
| Time saved per debugging incident | 5-15 minutes |
| Directories actively tracked | 5+ per agent |
| False positive rate | < 1% |

---

**Last Updated:** March 9, 2026  
**Maintained By:** ATLAS (Team Brain)  
**For:** Logan Smith / Metaphy LLC
