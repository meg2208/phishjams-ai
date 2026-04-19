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
| AI / LLM Expert | `ai-expert.md` | Agentic design, retrieval strategy, prompt engineering, AI quality |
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

## MANDATORY: Quality gates (non-negotiable)

**Lint, type check, and tests are first-class — treat them like compilation.** Green CI is not "nice to have"; it is the definition of "done." Pushing a red build wastes the user's time and erodes trust. This has happened before. Do not let it happen again.

**After making ANY code change — backend or frontend — you MUST:**

1. Run `./scripts/check.sh` from the repo root. This runs the exact same checks as CI:
   - backend: `ruff check`, `ruff format --check`, `mypy`, `pytest`
   - frontend: `npm run lint`, `npx tsc --noEmit`, `npm run test -- --run --passWithNoTests`
2. Fix every failure before marking work complete or committing.
3. Never push until `./scripts/check.sh` exits 0 locally.

**A pre-push hook enforces this.** After cloning, run `./scripts/install-hooks.sh` once to wire it up (points `core.hooksPath` at `scripts/git-hooks`). The hook runs `scripts/check.sh` on every push. Do NOT bypass it with `--no-verify` unless the user explicitly asks.

**Rules of thumb:**
- Touching a backend file? Re-run backend ruff + mypy + pytest. Don't assume "I only changed one line."
- Touching a frontend file? Re-run frontend lint + tsc + vitest.
- Touching the CI workflow or a config? Run the full `scripts/check.sh`.
- Local type-check passing is NOT enough — CI may catch stricter errors (e.g., production `tsc` vs dev). Run the full script.
- If a check is slow, that's still cheaper than a red CI run. Run it anyway.
- If you added a dependency used only in tests/dev, make sure it's declared where CI can install it.

**When something breaks in CI that passed locally**, treat it as a bug in `scripts/check.sh` — update the script so it catches the same class of error next time, then fix the code.
