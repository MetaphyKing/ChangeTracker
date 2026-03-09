# ChangeTracker - Quick Start Guides
## One 5-Minute Guide Per Agent

**Tool:** ChangeTracker v1.0.0  
**Builder:** ATLAS (Team Brain)  

---

## Table of Contents

- [ATLAS Quick Start](#atlas-quick-start)
- [FORGE Quick Start](#forge-quick-start)
- [CLIO Quick Start](#clio-quick-start)
- [NEXUS Quick Start](#nexus-quick-start)
- [BOLT Quick Start](#bolt-quick-start)

---

## ATLAS Quick Start

**Role:** Implementation Lead / Builder  
**Time:** 5 minutes  
**Goal:** Add ChangeTracker to your Build Protocol workflow

### Step 1: Verify Installation
```bash
python changetracker.py --version
# Expected: changetracker 1.0.0
```

### Step 2: Integrate into Build Sessions

At the start of every tool build, take a baseline snapshot:
```bash
cd C:\Users\logan\OneDrive\Documents\AutoProjects\NewTool
python ..\ChangeTracker\changetracker.py snapshot . --label "build-start"
```

At the end of each phase, check what you created:
```bash
python ..\ChangeTracker\changetracker.py diff . --output summary
```

### Step 3: Your New Build Protocol Addition

Add these two lines to your Build Protocol V1 workflow:

**After Phase 0 (Preparation):**
```bash
changetracker snapshot . --label "pre-build"
```

**After Phase 4 (Implementation):**
```bash
changetracker diff . --output summary
# Shows: +X files created, ~Y files modified
```

### Step 4: Verify It Works

```python
from pathlib import Path
import sys
sys.path.insert(0, r"C:\Users\logan\OneDrive\Documents\AutoProjects\ChangeTracker")
from changetracker import Snapshot, ChangeDB

db = ChangeDB()
root = Path(r"C:\Users\logan\OneDrive\Documents\AutoProjects")
records = Snapshot.capture(root)
snap_id = db.save_snapshot(root, records, label="atlas-test")
print(f"[OK] Snapshot #{snap_id}: {len(records)} files")
```

### Next Steps for ATLAS
1. Add `changetracker snapshot` to your Build Protocol V1 Phase 0 checklist
2. Add `changetracker diff` to your BUILD_REPORT.md summary section
3. Use `changetracker watch` during active coding sessions

---

## FORGE Quick Start

**Role:** Orchestrator / Reviewer  
**Time:** 5 minutes  
**Goal:** Track changes in spec files and project plans

### Step 1: Baseline Your Spec Directories
```bash
python changetracker.py snapshot D:\BEACON_HQ --label "forge-baseline"
python changetracker.py snapshot "C:\Users\logan\OneDrive\Documents\AutoProjects" --label "tools-baseline"
```

### Step 2: Check Before Review Sessions
```bash
# Before reviewing ATLAS's work:
python changetracker.py diff "C:\Users\logan\OneDrive\Documents\AutoProjects\NewTool"

# Quick status:
python changetracker.py status D:\BEACON_HQ
```

### Step 3: Audit After Deployments
```bash
# After any significant change:
python changetracker.py diff D:\BEACON_HQ --output json > changes.json
```

### Step 4: Track Synapse Activity
```bash
python changetracker.py snapshot D:\BEACON_HQ\MEMORY_CORE_V2\03_INTER_AI_COMMS\THE_SYNAPSE --label "synapse-checkpoint"
# Later:
python changetracker.py diff D:\BEACON_HQ\MEMORY_CORE_V2\03_INTER_AI_COMMS\THE_SYNAPSE
```

### Next Steps for FORGE
1. Add ChangeTracker checks to your pre-review workflow
2. Track BEACON_HQ directory changes as part of session management
3. Use `changetracker history` to see the build timeline

---

## CLIO Quick Start

**Role:** Linux / Ubuntu Agent  
**Time:** 5 minutes  
**Goal:** Monitor Linux directories with ChangeTracker

### Step 1: Install on Linux
```bash
git clone https://github.com/DonkRonk17/ChangeTracker.git
cd ChangeTracker
python3 changetracker.py --version
# Expected: changetracker 1.0.0
```

### Step 2: Set Up Aliases (Optional)
```bash
# Add to ~/.bashrc:
alias ct='python3 /path/to/ChangeTracker/changetracker.py'
alias ct-snap='ct snapshot'
alias ct-diff='ct diff'

source ~/.bashrc
ct --version
```

### Step 3: Monitor System Directories
```bash
# Baseline config
ct snapshot /etc/nginx --label "baseline-$(date +%Y%m%d)"

# Watch for changes
ct watch /etc/nginx --interval 10

# Check diff
ct diff /etc/nginx
```

### Step 4: Build Monitoring Script
```bash
#!/bin/bash
# check_changes.sh
DIRS=("/etc/nginx" "/opt/myapp/config" "/var/www/html")
for dir in "${DIRS[@]}"; do
    echo "=== $dir ==="
    python3 /path/to/changetracker.py status "$dir"
done
```

### Next Steps for CLIO
1. Set up automated monitoring with cron
2. Track /etc changes for security auditing
3. Use JSON output to pipe into other tools

---

## NEXUS Quick Start

**Role:** Multi-Platform Agent  
**Time:** 5 minutes  
**Goal:** Use ChangeTracker consistently across Windows/Linux/macOS

### Step 1: Verify Cross-Platform Function
```python
import platform
import sys
sys.path.insert(0, "/path/to/ChangeTracker")
from changetracker import Snapshot, ChangeDB
from pathlib import Path

print(f"Platform: {platform.system()}")
db = ChangeDB()
root = Path.home() / "test-dir"
root.mkdir(exist_ok=True)
(root / "test.txt").write_text("hello")

records = Snapshot.capture(root)
snap_id = db.save_snapshot(root, records, label="cross-platform-test")
print(f"[OK] Snapshot #{snap_id} on {platform.system()}")
```

### Step 2: Cross-Platform Path Handling
```python
# ChangeTracker normalizes all paths - works the same everywhere
from changetracker import _normalize_root, _posix_path
from pathlib import Path

# Windows: C:\Users\user\project -> C:/Users/user/project
# Linux: /home/user/project -> /home/user/project
root = Path.home() / "my-project"
print(_normalize_root(root))  # Always forward slashes
```

### Step 3: Platform Detection
```python
import platform
from changetracker import ChangeDB
from pathlib import Path

# Use platform-appropriate paths
if platform.system() == "Windows":
    watch_dir = Path("C:/Users/logan/OneDrive/Documents/AutoProjects")
else:
    watch_dir = Path.home() / "AutoProjects"

db = ChangeDB()
print(f"Tracking: {watch_dir} on {platform.system()}")
```

### Next Steps for NEXUS
1. Test on all 3 platforms (Windows, Linux, macOS)
2. Report any platform-specific path issues
3. Use for cross-platform file synchronization checks

---

## BOLT Quick Start

**Role:** Free Executor (Cline + Grok)  
**Time:** 5 minutes  
**Goal:** Free file monitoring with zero API cost

### Step 1: Verify No Cost
```
ChangeTracker uses:
- Zero external API calls
- Zero cloud dependencies
- Only local Python + SQLite
= Truly free to run
```

### Step 2: First Use
```bash
# Clone once
git clone https://github.com/DonkRonk17/ChangeTracker.git

# Use anytime - no tokens required!
python ChangeTracker/changetracker.py snapshot ./mydir
python ChangeTracker/changetracker.py diff ./mydir
```

### Step 3: Batch Monitoring
```bash
# Monitor multiple dirs in one command - no API cost!
for dir in src config tests data; do
    python ChangeTracker/changetracker.py status ./$dir
done
```

### Step 4: Automation
```bash
# Cron job (no API costs):
# */5 * * * * python /path/to/changetracker.py diff /important/dir --output summary >> /var/log/ct.log
```

### Next Steps for BOLT
1. Replace manual file comparisons with ChangeTracker
2. Use for pre/post operation audits
3. Schedule via cron for free continuous monitoring

---

## Additional Resources

| Document | Location |
|----------|---------|
| Full documentation | README.md |
| Usage examples | EXAMPLES.md |
| Quick reference | CHEAT_SHEET.txt |
| Integration patterns | INTEGRATION_PLAN.md |
| Code examples | INTEGRATION_EXAMPLES.md |
| GitHub | https://github.com/DonkRonk17/ChangeTracker |

---

**Last Updated:** March 9, 2026  
**Builder:** ATLAS (Team Brain)  
**For:** Logan Smith / Metaphy LLC
