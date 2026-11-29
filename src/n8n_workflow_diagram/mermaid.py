"""Mermaid flowchart output: renders natively in GitHub Markdown, GitLab and many docs tools."""

from __future__ import annotations

from .model import Graph

CLASS_STYLE = {
    "trigger": "fill:#ffe5e1,stroke:#ff6d5a",
    "flow": "fill:#dbeafe,stroke:#3b82f6",
    "code": "fill:#fef3c7,stroke:#f59e0b",
    "data": "fill:#ede9fe,stroke:#8b5cf6",
    "http": "fill:#e2e8f0,stroke:#64748b",
    "ai": "fill:#fce7f3,stroke:#ec4899",
    "app": "fill:#d1fae5,stroke:#10b981",
}


def _label(text: str) -> str:
    text = text.replace("&", "#amp;").replace('"', "#quot;").replace("<", "#lt;").replace(">", "#gt;")
    return " ".join(text.split())


def render(graph: Graph, direction: str = "LR") -> str:
    ids = {n.name: f"n{i}" for i, n in enumerate(graph.nodes)}
    lines = [f"flowchart {direction}"]
    for n in graph.nodes:
        label = f'"{_label(n.name)}"'
        i = ids[n.name]
        if n.category == "trigger":
            shape = f"{i}([{label}])"
        elif n.type.split(".")[-1] in ("if", "switch", "filter"):
            shape = f"{i}{{{label}}}"
        else:
            shape = f"{i}[{label}]"
        lines.append(f"    {shape}:::{n.category}{'disabled' if n.disabled else ''}")
    for e in graph.edges:
        arrow = "-->" if e.kind == "main" else "-.->"
        label = f'|"{_label(e.label)}"|' if e.label else ""
        lines.append(f"    {ids[e.src]} {arrow}{label} {ids[e.dst]}")
    for cat, style in CLASS_STYLE.items():
        lines.append(f"    classDef {cat} {style}")
        lines.append(f"    classDef {cat}disabled {style},stroke-dasharray:4 3,opacity:0.5")
    return "\n".join(lines) + "\n"


def markdown(graph: Graph, direction: str = "LR") -> str:
    return f"```mermaid\n{render(graph, direction)}```\n"
