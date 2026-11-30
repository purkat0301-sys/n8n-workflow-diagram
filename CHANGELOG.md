# Changelog

Dates are Asia/Shanghai.

## [0.2.0] - 2026-11-30
- pre-commit hooks in `.pre-commit-hooks.yaml`: `n8n-workflow-diagram` draws an SVG next to each committed workflow JSON and stops the commit once when a diagram was created or changed; `n8n-workflow-diagram-check` only verifies. CI runs both hooks with `pre-commit try-repo` in a fresh repository.
- Ready-made GitHub Actions workflow in `examples/github-actions/n8n-diagrams.yml` that fails a pull request when a diagram is missing or out of date.
- New options: `--beside` (write next to each input, also for a single file), `--skip-invalid` (skip JSON that is not a workflow), `--exit-code` (exit 1 when something was written), `--scale` and `--max-width` (SVG display size for very wide workflows; the viewBox is unchanged).
- Output files whose content is unchanged are no longer rewritten.
- 7 new tests (36 in total).

## [0.1.0] - 2026-11-29
- SVG and Mermaid output from n8n workflow exports; folder input; `--check`.
- Branch labels for IF, Switch, Loop Over Items, Filter and error outputs; AI sub-node connections.
- Sticky notes (optional), disabled nodes, automatic layout fallback.
- CI validates generated Mermaid with the real Mermaid parser.
