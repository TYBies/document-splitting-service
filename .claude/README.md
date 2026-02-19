# Claude Code Configuration

Multi-agent development workflow for the Document Splitting Service. Specialized agents, skills, hooks, and MCP servers configured for a Python/Poetry/FastAPI project.

## Structure

```
.claude/
├── agents/              ← Subagents with isolated context
│   ├── architect.md     ← System design, API contracts, ADRs (Opus)
│   ├── developer.md     ← Production code, features, bug fixes (Sonnet)
│   ├── security.md      ← Threat modeling, vulnerability hunting (Opus)
│   ├── critic.md        ← Code smells, dead code, tech debt (Opus)
│   ├── devops.md        ← CI/CD, Docker, monitoring (Sonnet)
│   ├── qa.md            ← Test strategy, gap analysis, test writing (Sonnet)
│   ├── performance.md   ← Bottlenecks, memory leaks, scaling (Sonnet)
│   └── orchestrator.md  ← Multi-agent coordination (Opus)
├── commands/            ← Slash commands
│   └── code-critic-agent.md
├── skills/              ← Reusable skill definitions (subdirectory/SKILL.md format)
│   ├── engineering-principles/SKILL.md  ← Core principles (all agents)
│   ├── code-review/SKILL.md             ← Code review checklist
│   ├── commit-guard/SKILL.md            ← Pre-commit quality gate (/commit-guard)
│   ├── deploy/SKILL.md                  ← Deployment procedure (/deploy)
│   ├── refactor/SKILL.md                ← Safe refactoring workflow
│   ├── security-review/SKILL.md         ← Security review checklist
│   └── generate-tests/SKILL.md          ← Test generation workflow
├── hooks/
│   └── templates.md     ← Hook templates for other stacks
├── settings.json        ← Permissions, hooks (team-shared)
└── README.md            ← This file

.mcp.json                ← MCP server configuration (project root)
```

## Agents

| Agent | Model | Purpose |
|-------|-------|---------|
| `architect` | Opus | System design, API contracts, data models, ADRs |
| `developer` | Sonnet | Production code, implementation, bug fixes |
| `security` | Opus | Threat modeling, vulnerability hunting, OWASP |
| `critic` | Opus | Code smells, dead code, design flaws, tech debt |
| `devops` | Sonnet | CI/CD, Docker, IaC, monitoring, deployment |
| `qa` | Sonnet | Test strategy, gap analysis, test writing |
| `performance` | Sonnet | Bottlenecks, N+1 queries, memory leaks, scaling |
| `orchestrator` | Opus | Multi-agent coordination and conflict resolution |

Agents run in isolated context windows and are auto-delegated based on task type.

## Hooks

- **PreToolUse (Write/Edit):** Blocks writes to sensitive files (`.env`, private keys)
- **PreToolUse (Bash):** Blocks destructive commands (rm -rf, force push to main/develop)
- **PostToolUse (Write/Edit):** Auto-formats Python files with Black + Ruff

## MCP Servers

- **Context7:** Up-to-date library documentation
- **Sequential Thinking:** Multi-step reasoning for complex tasks

## Customization

- `settings.json` — adjust hooks, permissions (team-shared, committed)
- `settings.local.json` — personal overrides (git-ignored)
- Agent files — tune system prompts for specific needs
