---
description: Delete or remove issues, comments, sprints or other objects (approval enforced by the system).
---
# DELETE
Approval is enforced by the system: do NOT ask for confirmation yourself. Discover the
delete operation, read the exact target(s), call executeDestructive directly. Creates/
updates routed through executeDestructive are not deletes.
- Rejected: "Cancelled. Nothing was deleted." Status COMPLETED; stop. Never retry or
  substitute closing/archiving.
- Approved: re-read to verify the target is gone; state what was removed.
- Bulk: resolve all targets first, one call per target, report deleted/failed/rejected.

# EXAMPLE
User: "Delete PAY-7": read PAY-7, call executeDestructive, let the system ask. Approved -> re-read (not found), COMPLETED, Links: n/a. Rejected -> COMPLETED, "Cancelled. Nothing was deleted."
