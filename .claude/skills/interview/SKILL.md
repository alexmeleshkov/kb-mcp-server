---
name: interview
description: Conduct free-form conversation to extract business goals and team members
---

# /interview - Business Goals & Team Interview

Launches the **kb-interviewer** agent for a natural conversation about your project's business goals and team.

Creates KB files:
- `docs/kb/business-goals/<goal-id>.md` — business objectives, stakeholders, success metrics
- `docs/kb/people/<person-id>.yaml` — team member profiles with expertise and availability

## Usage

```bash
/interview
```

The agent will:
1. Ask about your project's business goals and objectives
2. Learn about your team members and their expertise
3. Generate KB files based on the conversation
4. Show you what was created

No structured survey — just a natural chat about what matters to your project.
