> **Need a picture of your n8n workflow for a README, a pull request or a template page? Start here.**
> n8n-workflow-diagram turns a `workflow.json` export into an SVG or a Mermaid chart, with no account, no browser and no dependencies.

<div align="center">

# n8n-workflow-diagram

**Draw n8n workflows as SVG or Mermaid, straight from the exported JSON.**

[![CI](https://github.com/purkat0301-sys/n8n-workflow-diagram/actions/workflows/ci.yml/badge.svg)](https://github.com/purkat0301-sys/n8n-workflow-diagram/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](pyproject.toml)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)

<img src="docs/kitchen-sink.svg" alt="Diagram of an n8n workflow with a switch, a loop, AI sub-nodes and a sticky note" width="900">

<sub>Made by <code>n8n-workflow-diagram tests/fixtures/kitchen-sink.json -o docs/kitchen-sink.svg --notes</code>. The fixture is a made-up workflow that uses every feature.</sub>

</div>

---

## Why

n8n workflows are JSON, so on GitHub nobody can see what one does. People paste canvas screenshots that go stale, or skip the picture. This tool draws the graph from the file itself, so the diagram can be regenerated and checked in CI.

- **Same layout as the n8n canvas.** It uses the node positions stored in the export.
- **Safe to share.** Only node names, types and wiring are drawn. Parameters, URLs and credentials never reach the output (there is a test for that).
- **Branches are labelled** the way n8n labels them: `true` / `false` for IF, the rule name for Switch, `done` / `loop` for Loop Over Items, `success` / `error` for nodes with an error output.
- **Two formats.** SVG for exact layout, Mermaid for diagrams that GitHub renders from text and shows in a pull-request diff.

## Quick start

```bash
pip install git+https://github.com/purkat0301-sys/n8n-workflow-diagram

n8n-workflow-diagram workflow.json -o diagram.svg      # SVG
n8n-workflow-diagram workflow.json -o diagram.md       # Mermaid inside a Markdown fence
n8n-workflow-diagram workflow.json --format mermaid    # Mermaid to stdout
```

Point it at a folder to draw every `workflow.json` inside (for example a templates repo):

```bash
n8n-workflow-diagram templates/ -o docs/diagrams/
```

## Mermaid example

This chart is the real output of `n8n-workflow-diagram examples/workflow-health-monitor.json --format markdown`. GitHub draws it from the text:

```mermaid
flowchart LR
    n0(["Error Trigger"]):::trigger
    n1(["Every day at 08:00"]):::trigger
    n2["Settings"]:::data
    n3{"Is this a failure event?"}:::flow
    n4["Format failure alert"]:::code
    n5["Send failure alert"]:::app
    n6["Read watchlist"]:::code
    n7["Get recent executions"]:::app
    n8["Build health report"]:::code
    n9{"Anything to send?"}:::flow
    n10["Send daily digest"]:::app
    n0 --> n2
    n1 --> n2
    n2 --> n3
    n3 -->|"true"| n4
    n3 -->|"false"| n6
    n4 --> n5
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 -->|"true"| n10
    classDef trigger fill:#ffe5e1,stroke:#ff6d5a
    classDef triggerdisabled fill:#ffe5e1,stroke:#ff6d5a,stroke-dasharray:4 3,opacity:0.5
    classDef flow fill:#dbeafe,stroke:#3b82f6
    classDef flowdisabled fill:#dbeafe,stroke:#3b82f6,stroke-dasharray:4 3,opacity:0.5
    classDef code fill:#fef3c7,stroke:#f59e0b
    classDef codedisabled fill:#fef3c7,stroke:#f59e0b,stroke-dasharray:4 3,opacity:0.5
    classDef data fill:#ede9fe,stroke:#8b5cf6
    classDef datadisabled fill:#ede9fe,stroke:#8b5cf6,stroke-dasharray:4 3,opacity:0.5
    classDef http fill:#e2e8f0,stroke:#64748b
    classDef httpdisabled fill:#e2e8f0,stroke:#64748b,stroke-dasharray:4 3,opacity:0.5
    classDef ai fill:#fce7f3,stroke:#ec4899
    classDef aidisabled fill:#fce7f3,stroke:#ec4899,stroke-dasharray:4 3,opacity:0.5
    classDef app fill:#d1fae5,stroke:#10b981
    classDef appdisabled fill:#d1fae5,stroke:#10b981,stroke-dasharray:4 3,opacity:0.5
```

## Keep diagrams from going stale

```bash
n8n-workflow-diagram workflow.json -o docs/diagram.svg --check   # exit 1 if missing or out of date
```

This repo's own CI does exactly that for its examples, and also parses every generated Mermaid file with the real Mermaid parser.

**pre-commit hook.** Add to `.pre-commit-config.yaml`; each committed workflow JSON gets an SVG next to it (`flow.json` -> `flow.svg`), other JSON files are skipped, and the commit stops once so you can `git add` a new or changed diagram:

```yaml
- repo: https://github.com/purkat0301-sys/n8n-workflow-diagram
  rev: <commit SHA>   # no release tags yet
  hooks:
    - id: n8n-workflow-diagram        # or n8n-workflow-diagram-check to only verify
```

**GitHub Actions.** Copy [examples/github-actions/n8n-diagrams.yml](examples/github-actions/n8n-diagrams.yml): on each pull request it fails if a diagram is missing or out of date and lists which ones.

## Options

| Option | Meaning |
|---|---|
| `-o FILE` | Output; the format follows `.svg`, `.mmd` or `.md`. With several inputs, a folder |
| `--format svg\|mermaid\|markdown` | Choose the format explicitly (default: from `-o`, else SVG) |
| `--notes` | Draw sticky notes as yellow boxes with their heading (SVG) |
| `--direction LR\|TD` | Mermaid direction |
| `--check` | Write nothing; exit 1 if the output file is missing or differs |
| `--beside` | Write each diagram next to its workflow (`flow.json` -> `flow.svg`), also for a single input |
| `--skip-invalid` | Skip JSON files that are not n8n workflows instead of failing |
| `--exit-code` | Exit 1 if any diagram was created or changed (used by the pre-commit hook) |
| `--scale 0.5`, `--max-width 1600` | SVG display size for very wide workflows; the drawing itself is unchanged and stays sharp |

Accepted input: a single workflow export, or a JSON list of workflows (n8n's multi-workflow export). Missing positions fall back to an automatic left-to-right layout; connections to missing nodes become warnings.

## What it is not

- Not a viewer for execution data and not an editor.
- SVG shows names and wiring only; it does not render n8n's node icons.
- Layout is the n8n canvas layout, so crossing lines in the workflow show up as crossing lines here.
- Checked against workflow exports from n8n 2.49.8 and the output names defined in that version's own nodes. Other versions will mostly work; if a node type shows a wrong branch label, please open an issue.

## Compared with other options

- **Canvas screenshots** need no tooling and go stale silently.
- **[LudwigGerdes/workflow-render](https://github.com/LudwigGerdes/workflow-render)** (TypeScript) also renders workflow JSON to SVG and PNG offline, and handles execution JSON; this project is Python with zero dependencies, adds Mermaid output and the `--check` mode, and has no PNG export. I found these two by searching GitHub on 2026-11-29 and did not run the other tool.

## Develop

```bash
python -m pip install -r requirements-dev.txt -e .
python -m pytest
```

Dependencies are pinned (`requirements-dev.txt`, `ci/mermaid/package-lock.json`) and the workflow actions are pinned to commit SHAs. Plan: [ROADMAP.md](ROADMAP.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## License

MIT, see [LICENSE](LICENSE). n8n is a trademark of its owner; this project is not affiliated with n8n GmbH.
