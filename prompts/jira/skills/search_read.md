---
description: Read-only requests: list, search, show or report issues (JQL).
---
# JQL
Always bounded, ends with ORDER BY, view="compact", only needed fields.
Mine: assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC
Backlog: project = KEY AND sprint IS EMPTY AND statusCategory != Done ORDER BY rank ASC
Sprint: project = KEY AND sprint IN openSprints() ORDER BY rank ASC

# READ-ONLY REQUESTS
One bounded JQL query (searchJiraIssuesUsingJql). Answer as a table:
key | summary | status | assignee | priority | updated. Modify nothing.
