# ChangeTracker - Build Coverage Plan
## Phase 1 Deliverable | Build Protocol V1

**Tool Name:** ChangeTracker  
**Version:** 1.0.0  
**Builder:** ATLAS (Team Brain Implementation Lead)  
**For:** Logan Smith / Metaphy LLC  
**Date:** March 9, 2026  
**Build Protocol:** V1 (9-Phase Methodology)

---

## Project Scope

### One-Sentence Purpose
ChangeTracker is a passive file system change monitoring daemon that watches directories, records every modification to SQLite with timestamps and checksums, and reports diffs on demand.

### Problem Statement
The Team Brain has HashGuard (did a file change?), DiffPilot (what changed between two files?), and TerminalRewind (what commands changed things?). But there is NO tool that:
- Continuously watches a directory tree for changes in the background
- Maintains a tamper-evident history of every file change with timestamps
- Can answer "what changed since I was last here?" with a single command
- Shows exactly which lines changed between the previous and current version

**Real pain points solved:**
1. "When did this config file change, and what changed?" (debugging)
2. "Did anyone modify these production files while I was away?" (security)
3. "Show me everything that changed in the last 2 hours" (audit trail)
4. "Watch this folder and alert me to any changes" (monitoring)

### Solution
A zero-dependency Python CLI tool that:
- Takes a snapshot of a directory tree (file paths + checksums + sizes + mtimes)
- Stores snapshots in a local SQLite database
- On subsequent runs, diffs the current state against the stored snapshot
- Reports added/removed/modified files with inline content diffs
- Supports a watch mode that polls on a configurable interval
- All data stored locally at `~/.changetracker/`

### Delta Change Detection Philosophy
Following Logan's principle: start simple. Use SHA-256 checksums to detect WHAT changed, then use Python's stdlib `difflib` to show HOW it changed. No inotify/fsevents complexity for v1.0 — polling is sufficient and cross-platform.

---

## Success Criteria

1. `changetracker snapshot <dir>` — captures state, stores in SQLite
2. `changetracker diff <dir>` — compares current state vs last snapshot, shows changes
3. `changetracker watch <dir>` — polls directory, prints changes as they happen
4. `changetracker history <dir>` — lists all recorded snapshots with timestamps
5. `changetracker status <dir>` — quick one-liner: N files, N changes since last snapshot
6. All commands work on Windows (PowerShell) and Linux (bash)
7. Zero external dependencies (pure Python stdlib: sqlite3, hashlib, difflib, pathlib, argparse)
8. 15+ tests, 100% passing

---

## Integration Points

**Team Brain Tools:**
- **HashGuard** — ChangeTracker extends HashGuard's "did it change?" with "how did it change?" and "when?"
- **DiffPilot** — ChangeTracker calls DiffPilot for rich rendering if available; falls back to stdlib difflib
- **SessionMirror** — ChangeTracker can snapshot a directory before/after an agent session
- **AgentHealth** — Track file system activity as an agent health signal
- **SynapseLink** — Send alerts when watched files change
- **LogRotator** — Watch log directories for rotation events
- **SecretScanner** — Watch for new .env or credential files appearing in a directory

**BCH Integration:**
Not in scope for v1.0 — filesystem watching is local-only. Can be added in v1.1 if BCH needs remote file monitoring.

---

## Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Large directories (50k+ files) slow snapshot | Medium | Medium | Add `--max-files` limit, skip `node_modules`/`.git` by default |
| Binary files break diff display | High | Low | Detect binary files by scanning first 8KB for null bytes; skip content diff |
| Symlinks cause infinite loops | Low | High | `os.walk` with `followlinks=False` by default |
| SQLite concurrent writes (watch mode + manual) | Low | Medium | Use WAL journal mode, retry on SQLITE_LOCKED |
| Windows path separators in stored paths | Medium | Medium | Normalize all paths with `Path().as_posix()` before storage |

---

## Quality Requirements

- Phase score: 99%+ on all phases
- Test coverage: 15+ unit tests, 5+ integration tests, 100% passing
- README: 400+ lines
- EXAMPLES.md: 10+ working examples
- Zero external dependencies
- Cross-platform (Windows + Linux + macOS)
- ASCII-safe output (no Unicode emoji in Python code)

---

## File Structure

```
ChangeTracker/
├── changetracker.py           # Main script (~500 LOC)
├── test_changetracker.py      # Test suite (15+ tests)
├── README.md                  # 400+ lines
├── EXAMPLES.md                # 10+ examples
├── CHEAT_SHEET.txt            # Quick reference
├── LICENSE                    # MIT
├── requirements.txt           # Empty (stdlib only)
├── setup.py                   # Package setup
├── .gitignore                 # Git ignores
├── BUILD_COVERAGE_PLAN.md     # This file
├── BUILD_AUDIT.md             # Phase 2
├── ARCHITECTURE.md            # Phase 3
├── BUILD_REPORT.md            # Phase 8
├── INTEGRATION_PLAN.md        # Phase 7
├── QUICK_START_GUIDES.md      # Phase 7
├── INTEGRATION_EXAMPLES.md    # Phase 7
└── branding/
    └── BRANDING_PROMPTS.md    # Phase 6
```

---

## Phase 1 Score

| Criterion | Points | Status |
|-----------|--------|--------|
| Tool selected and justified | 25 | [OK] |
| Problem/solution clearly defined | 25 | [OK] |
| Features planned (core + advanced) | 20 | [OK] |
| Technical approach determined | 20 | [OK] |
| Integration potential identified | 10 | [OK] |
| **TOTAL** | **100** | **100/100** |

**Phase 1 Score: 100/100 - PASS**

---

**Built by:** ATLAS (Team Brain)  
**For:** Logan Smith / Metaphy LLC  
**Protocol:** Build Protocol V1 - 9 Phases
