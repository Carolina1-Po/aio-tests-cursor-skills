# AIO Tests — Cursor skills

Cursor **agent skills** for working with **AIO Tests** (ProofPilot): REST API usage and creating **BDD/Gherkin** test cases from **Jira** tickets.

## Contents

| Skill | Purpose |
| ----- | ------- |
| [`aio-tests-api-connection`](.cursor/skills/aio-tests-api-connection/SKILL.md) | Auth, base URL, project keys (`DEV`, `SOUTH`, `LOKA`), endpoints, status IDs, troubleshooting. |
| [`aio-jira-aio-test-creation`](.cursor/skills/aio-jira-aio-test-creation/SKILL.md) | Jira → Gherkin → AIO API (Draft), folders, Jira linking, QA handoff. |

## Install (clone this repo)

Copy or symlink the two skill folders into your **project** or **user** Cursor skills directory.

**Per repository (team default):**

```text
<your-repo>/.cursor/skills/aio-tests-api-connection/SKILL.md
<your-repo>/.cursor/skills/aio-jira-aio-test-creation/SKILL.md
```

**Per user (all projects on your machine):**

```text
~/.cursor/skills/aio-tests-api-connection/SKILL.md
~/.cursor/skills/aio-jira-aio-test-creation/SKILL.md
```

After copying, Cursor discovers skills by the `name` field in each `SKILL.md` frontmatter.

## Prerequisites

- **Cursor** with agent chat.
- **Atlassian MCP** (or equivalent) if the agent should read Jira from the ticket URL.
- **AIO API token** per person: Jira → **AIO Tests** → gear → **My Settings** → **API Token**. Never commit tokens; do not paste them into this repository.

## AIO API token (personal — never in this repo)

This repo is cloned by multiple people. **Do not** store your AIO token in this project.

Use **one** of these on **your machine only**:

- **Environment:** `export AIO_TOKEN='…'` (raw token, same value as after `AioAuth ` in the header), e.g. in your shell profile, or  
- **User file:** create `~/.aio_token` with **one line** (raw token only) and `chmod 600 ~/.aio_token`.

Scripts such as `scripts/loka_deidentified_cases.py` read `AIO_TOKEN` first, then `~/.aio_token`.

## LOKA — Deidentified Referrals (LOKA-629 / LOKA-725)

From the repo root (with your token available as above):

```bash
python3 scripts/loka_deidentified_cases.py
```

This selects the **Deidentified Referrals report** folder on **LOKA**, searches for overlapping AIO cases, **links** Jira requirement IDs, and creates **at most two** net-new BDD cases when gaps are detected.

## Updating from upstream

If this repo is the source of truth for your team, pull `main` and recopy the `SKILL.md` files into `.cursor/skills/` in downstream repos, or add this repo as a submodule and copy paths accordingly.

## License

Add a license file if your organization requires one; this repository ships documentation and skill text only.
