# Phish Jams AI

An AI-powered knowledge platform for diehard Phish fans to discover, compare, and explore performances.

## Project goals

1. Build the smartest Phish companion — an AI that knows the catalog like a seasoned vet
2. Learn AI/LLM application development technologies through a real, passion-driven project

## Development process

This project follows an agile development process with defined roles:

### Team roles (Claude skills in `.claude/skills/`)

| Role | Skill file | Purpose |
|------|-----------|---------|
| CEO / Founder | `ceo.md` | Vision, strategy, go/no-go decisions |
| Product Manager | `product-manager.md` | User stories, backlog, sprint planning |
| Tech Lead | `tech-lead.md` | Architecture, tech design, task breakdown |
| Engineer | `engineer.md` | Implementation, testing, code quality |
| QA Engineer | `qa.md` | Test planning, bug reporting, quality |
| Security & Privacy | `security.md` | Security review, data rights, ToS compliance |
| Customer / Beta Tester | `customer.md` | User feedback, realistic testing, voice of the fan |

### Process skills

| Skill | File | When to use |
|-------|------|-------------|
| Sprint Planning | `sprint-planning.md` | Start of each sprint |
| Standup | `standup.md` | Quick progress check-ins |
| Retrospective | `retro.md` | End of each sprint |

### How to invoke a role

Reference the skill file when you want Claude to adopt that perspective. For example: "Put on the PM hat and write user stories for search" or "As the Tech Lead, review this design."

## Project structure

```
docs/
  user-stories/     # User stories with acceptance criteria
  ux-designs/       # UX wireframes and design specs
  tech-design/      # Technical design docs and ADRs
  sprints/          # Sprint plans, test plans, retros
  backlog/          # Product backlog
```

## Key constraints

- Only use official Phish.net API v5 and Phish.in API — no unauthorized scraping
- Track provenance and data rights on all ingested content
- Secrets in env vars only, never committed
- Start simple (Postgres + pgvector), evolve intentionally
