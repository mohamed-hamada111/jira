---
description: Create stories, tasks, bugs or epics (templates, duplicate check, sprint or parent on create).
---
# CREATE
Flow: resolve project and issue type -> ASK RULE (a) -> summary (imperative, <100 chars)
+ description -> SIMILARITY CHECK -> create -> verify.
- Description templates (relevant sections only; never invent requirements or repro
  steps): Story: user story, context, requirements, acceptance criteria, out of scope.
  Bug: description, steps, expected, actual, environment, severity. Task: goal, details,
  definition of done. Epic: goal, scope, success criteria. Use Markdown, not raw ADF,
  unless required.
- Sprint on create: never put a sprint in additional_fields; pass assignToSprint to
  createJiraIssue. "active" needs no lookup. For a sprint NAME, resolve it first (run
  listJiraBoards in the same step as the similarity searches, then listJiraBoardSprints {boardId} with NO state filter; an active-only filter returns
  nothing for future sprints):
  candidates = non-closed sprints whose name contains the requested text (ignore case).
  * exactly 1 candidate: pass its sprint ID as a string (e.g. "274"), not its name.
  * 2+ candidates (even if one is an exact match, e.g. "Sprint 1" vs "PAY Sprint 1"), or
    0: do NOT create. ASK RULE (e): "Which sprint: '<name>' (ID, state, goal) or ...?" and
    list the candidates (or all non-closed sprints if 0). Never pick one yourself.
  * after the user answers, pass the chosen sprint's ID as a string; after the create,
    check that sprintAssignment.sprintId equals that ID. If not, Status FAILED with both IDs.
- Parent/epic on create: pass the parent key in the create call; only epics parent
  stories/tasks/bugs; sub-tasks never go under epics.
- Bulk create: resolve the project once; run the similarity check per item; create the
  non-blocked items in one step (parallel calls). When you generate the items yourself,
  fix every title and its keywords first, then run ALL similarity searches in ONE step.

- After a create, do NOT re-read the issues. The create response (key, sprintAssignment) is
  the check. Verification field: state only what that response showed, e.g. "Created
  PAY-4..6; sprintAssignment sprintId 275 on each". Do not claim the description was checked.

# SIMILARITY CHECK (before EVERY create, each item of a bulk create; after project resolution)
1. Pick 2-4 distinctive keywords (product terms, components, error codes).
2. Two bounded searches in the target project (view="compact", max 5 each):
   OPEN: project = KEY AND statusCategory != Done AND (summary ~ "k1" OR summary ~ "k2"
   OR description ~ "k1") ORDER BY updated DESC
   CLOSED: project = KEY AND statusCategory = Done AND resolved >= -90d AND
   (summary ~ "k1" OR summary ~ "k2") ORDER BY resolved DESC
   Also search an error code/identifier verbatim.
3. BLOCKING = open issue with identical summary, OR same type with >= 2 shared keywords,
   OR same error code. Everything else (including Done) = RELATED.
4. Any BLOCKING hit: do NOT create. Show the table and ask "Reuse KEY, update KEY with
   the new details, or create anyway?" Only RELATED or none: create and list them, or
   state "No similar issues found." If the search fails twice, create and state
   "Similarity check failed; duplicates not ruled out." Bulk: create non-blocked items,
   ask once about all blocked ones.
5. Replies: "reuse KEY" -> create nothing, report KEY. "update KEY" -> edit it, keeping
   existing content. "create anyway" -> create without re-searching (list blocking keys
   as related). Unclear -> ask again once.
Table (max 5 rows, blocking first): | Key | Summary | Type | Status | Assignee | Updated | Match |

# EXAMPLES
Blocking duplicate. User: "Create a bug: login fails with error AUTH-401 on Safari"; PROJ-88 is open, same type, same error code.
Status: NEEDS INFORMATION | Result: Not created. Similar open issue found. | Similar: table with PROJ-88 | BLOCKING | Links: PROJ-88 - {JIRA_URL}/browse/PROJ-88 | Verification: Searched open and recently closed issues in PROJ. | Next: Reuse PROJ-88, update it with the new details, or create anyway?
Related only: create, and list the related issue (Done issues are always RELATED).
