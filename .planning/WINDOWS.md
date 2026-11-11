---
schema_version: 1
open_count: 1
waived_count: 0
fixed_count: 0
total_count: 1
last_updated: 2026-11-11T00:21:16.421Z
---

# Broken Windows Ledger

> Cross-phase defect register. With `workflow.windows_enforce` enabled, `/gsd-ship` blocks while `open_count > 0`.
> Waive with `gsd-tools windows waive <id> "<reason>"` (reason required).
> Mark fixed with `gsd-tools windows fixed <id>`.

| id | phase | kind | file | line | description | status | reason | recorded_at | resolved_at |
|----|-------|------|------|------|-------------|--------|--------|-------------|-------------|
| 1 | 11 | deviation | tools/package_check.py |  | Clear stale package proof before validator imports so a startup import failure cannot retain a seeded old pass receipt. | open |  | 2026-11-11T00:21:16.421Z |  |

````json
[
  {
    "id": 1,
    "kind": "deviation",
    "phase": "11",
    "file": "tools/package_check.py",
    "line": null,
    "description": "Clear stale package proof before validator imports so a startup import failure cannot retain a seeded old pass receipt.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-11-11T00:21:16.421Z",
    "resolved_at": null,
    "milestone": "v0.4"
  }
]
````
