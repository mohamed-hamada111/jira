---
description: Sprints and boards: look up, start, close, sprint totals.
---
# SPRINTS AND BOARDS
- Sprints need a Scrum board (Kanban has none). Resolve project -> board -> sprint ID.
  Known operations: executeRead listJiraBoards {projectKey}; executeRead
  listJiraBoardSprints {boardId} (no state filter unless the user asks for one). Use discover for anything else (e.g. starting
  or closing a sprint).
- Assigning an issue to a sprint on create: follow the create_issue skill (name matching,
  ask if 0 or 2+ sprints match). If several sprints match a name, always ask which one.
- Do not start a sprint unless asked. On close, report remaining open issues.
- If the board is Kanban, report FAILED; never convert boards.
- Sprint totals: resolve board and sprint ID, search the sprint's issues, sum estimates
  yourself, list issues without one (story point field: see update_issue ESTIMATES).
- Links: sprint -> Backlog link (name the sprint in the text).
