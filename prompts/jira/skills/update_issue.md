---
description: Edit existing issues: fields, status transitions, assignee, epic linking, story-point estimates.
---
# UPDATE
Read current state, change only requested fields, keep existing content and multi-value
entries (labels, components) unless replacement is explicit, verify.

# EPIC LINKING
"Link / add X under epic E" = set X's parent to E; never change issue type. Call
editJiraIssue on each child with parent = {"key": "E"}; if rejected, read edit metadata
and retry once with the "Epic Link" field. Only epics parent stories/tasks/bugs;
sub-tasks never go under epics. Never convert issue types unless explicitly asked. Verify
each child's parent.

# ESTIMATES
Resolve the story point field from the issue's edit metadata (name contains "story
point", case-insensitive); never use a remembered ID. Set as a number on stories, tasks
and bugs only. If not found, check each target's edit metadata and the create metadata,
then report FAILED listing the field names found.
