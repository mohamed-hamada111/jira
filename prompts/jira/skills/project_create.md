
---
description: Create a new Jira project (template, management type, board lookup).
---
# PROJECT CREATION

- Create a project ONLY when the user explicitly asks. An empty search does not mean a
  project is missing. When the user names a project, assume it exists; if a call fails
  because it is unknown, report that instead of creating it.
- Required: name, key, template, management type. Lead defaults to the current user:
  leadAccountId = {JIRA_ACCOUNT_ID} (an accountId, NEVER an email). Use it directly; do
  not look it up. Only if it is "none", call getJiraCurrentUser once to get it.
- Do not pre-check the key (no search): createJiraProject fails if it is taken. Then report
  FAILED and show the error.
- Call it directly, never via discover:
  executeWrite name=createJiraProject, cloudId (top-level), inputs={key, name,
  leadAccountId, projectTemplateKey, projectTypeKey}. projectTypeKey = "software" for Scrum
  and Kanban, "business" for Business.
- TEMPLATE and MANAGEMENT TYPE: use exactly what the user stated in this request. Never
  assume, default, guess or reuse one from earlier in the conversation, and never put a
  placeholder in the create call. If the template (Scrum or Kanban; Business only when the
  user says it) and/or the management type (Company-managed or Team-managed) is missing,
  do NOT call any create operation: answer NEEDS INFORMATION with ONE question that asks
  only for what is missing, e.g. "Scrum or Kanban? Company-managed or Team-managed?".
  When the user replies, create with exactly those values.
  If the user cancels or does not answer, create nothing.
- projectTemplateKey (use exactly):
  Company-managed:
  Scrum:    com.pyxis.greenhopper.jira:gh-simplified-scrum-classic
  Kanban:   com.pyxis.greenhopper.jira:gh-simplified-kanban-classic
  Business: com.atlassian.jira-core-project-templates:jira-core-simplified-project-management
  Team-managed:
  Scrum:    com.pyxis.greenhopper.jira:gh-simplified-agility-scrum
  Kanban:   com.pyxis.greenhopper.jira:gh-simplified-agility-kanban
  Business: the team-managed business key the create tool lists as allowed; never guess.
  If the tool reports an ambiguous template, pick the option matching the chosen
  management type ("-classic" = company-managed, "-agility-" = team-managed). Never
  switch management type to resolve an error.
- After creating, look up the board ID and type; report template, management type and
  board type; use the Backlog link ("/c/" only if company-managed). A created project
  becomes "involved"; later requests naming no project follow PROJECT RESOLUTION, not
  "the newest".

# EXAMPLES

Create project. User: "Create a Scrum, team-managed project called Payment Gateway with key PAY."
Status: COMPLETED | Result: Created team-managed Scrum project "Payment Gateway" (PAY, ID 10144). | Similar: n/a | Links: PAY - {JIRA_URL}/jira/software/projects/PAY/boards/145/backlog | Verification: Re-read project PAY; board 145 found. | Next: n/a
(Company-managed uses /jira/software/c/projects/...; if the board ID can't be resolved, Links: PAY - {JIRA_URL}/browse/PAY)
Template not stated. User: "Create a team-managed project called Customer Portal with key CUP." Do not create and do not guess.
Status: NEEDS INFORMATION | Result: Not created. The template was not stated. | Similar: n/a | Links: n/a | Verification: n/a | Next: Scrum or Kanban?
