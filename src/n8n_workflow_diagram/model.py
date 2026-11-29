"""Read an n8n workflow export into a small graph. Parameters are never kept."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

STICKY = "n8n-nodes-base.stickyNote"
SPECIAL_LABELS = {  # (type suffix, minimum typeVersion) -> output names, as defined by n8n's own nodes
    "splitInBatches": (3, ["done", "loop"]),
    "if": (1, ["true", "false"]),
    "filter": (1, ["kept", "discarded"]),
}


class DiagramError(Exception):
    pass


@dataclass
class Node:
    name: str
    type: str
    short: str
    category: str
    x: float
    y: float
    disabled: bool = False
    outputs: int = 1
    output_labels: dict[int, str] = field(default_factory=dict)


@dataclass
class Note:
    x: float
    y: float
    w: float
    h: float
    text: str


@dataclass
class Edge:
    src: str
    dst: str
    kind: str  # main, ai_languageModel, ai_tool, ...
    out_index: int
    label: str = ""


@dataclass
class Graph:
    name: str
    nodes: list[Node]
    notes: list[Note]
    edges: list[Edge]
    warnings: list[str] = field(default_factory=list)
    auto_layout: bool = False


def short_type(t: str) -> str:
    base = t.split(".")[-1]
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", base).strip().lower()


def categorise(t: str) -> str:
    base = t.split(".")[-1]
    low = base.lower()
    if "langchain" in t:
        return "trigger" if low.endswith("trigger") else "ai"
    if low.endswith("trigger") or low in ("webhook", "start", "formtrigger"):
        return "trigger"
    if low in ("if", "switch", "merge", "filter", "splitinbatches", "wait", "noop", "stopanderror", "compare datasets", "comparedatasets", "executeworkflow"):
        return "flow"
    if low in ("code", "function", "functionitem"):
        return "code"
    if low in ("set", "aggregate", "itemlists", "splitout", "summarize", "sort", "limit", "removeduplicates", "datetime", "crypto", "editimage", "html", "xml", "convertToFile".lower(), "extractfromfile"):
        return "data"
    if low in ("httprequest", "respondtowebhook", "graphql"):
        return "http"
    return "app"


def _output_labels(node: dict, base: str, n_out: int) -> dict[int, str]:
    labels: dict[int, str] = {}
    version = node.get("typeVersion", 1)
    try:
        version = float(version)
    except (TypeError, ValueError):
        version = 1.0
    if base in SPECIAL_LABELS:
        need, names = SPECIAL_LABELS[base]
        if version >= need:
            labels = dict(enumerate(names))
    if node.get("onError") == "continueErrorOutput" and base not in SPECIAL_LABELS and base != "switch":
        labels = {0: "success", 1: "error"}  # n8n adds a second, error output to such nodes
    if base == "switch":
        rules = ((node.get("parameters") or {}).get("rules") or {}).get("values") or []
        for i in range(n_out):
            key = rules[i].get("outputKey") if i < len(rules) and isinstance(rules[i], dict) else None
            labels[i] = str(key) if key else str(i)
    return labels


def _parse_one(wf: dict, source: str) -> Graph:
    raw_nodes = wf.get("nodes")
    if not isinstance(raw_nodes, list):
        raise DiagramError(f"{source}: no 'nodes' list; is this an n8n workflow export?")
    conns = wf.get("connections") or {}
    nodes, notes, warnings = [], [], []
    names: set[str] = set()
    for n in raw_nodes:
        if not isinstance(n, dict) or "name" not in n or "type" not in n:
            warnings.append("skipped a node without name or type")
            continue
        pos = n.get("position") or [0, 0]
        try:
            x, y = float(pos[0]), float(pos[1])
        except (TypeError, ValueError, IndexError):
            x = y = 0.0
        if n["type"] == STICKY:
            p = n.get("parameters") or {}
            notes.append(Note(x, y, float(p.get("width", 240)), float(p.get("height", 160)), str(p.get("content", ""))))
            continue
        base = n["type"].split(".")[-1]
        names.add(n["name"])
        nodes.append(Node(n["name"], n["type"], short_type(n["type"]), categorise(n["type"]), x, y,
                          bool(n.get("disabled")), 1, {}))
    if not nodes:
        raise DiagramError(f"{source}: the workflow has no nodes")
    by_name = {n.name: n for n in nodes}
    raw_by_name = {n["name"]: n for n in raw_nodes if isinstance(n, dict) and "name" in n}
    edges: list[Edge] = []
    for src, kinds in conns.items():
        if src not in by_name:
            warnings.append(f"connection from unknown node '{src}' ignored")
            continue
        for kind, outputs in (kinds or {}).items():
            for idx, targets in enumerate(outputs or []):
                for t in targets or []:
                    dst = t.get("node")
                    if dst not in by_name:
                        warnings.append(f"connection {src} -> '{dst}' points to a missing node; ignored")
                        continue
                    edges.append(Edge(src, dst, kind, idx))
                    if kind == "main":
                        by_name[src].outputs = max(by_name[src].outputs, idx + 1)
    for n in nodes:
        base = n.type.split(".")[-1]
        n.output_labels = _output_labels(raw_by_name[n.name], base, n.outputs)
    for e in edges:
        if e.kind == "main":
            src = by_name[e.src]
            if src.outputs > 1 or src.output_labels.get(e.out_index):
                e.label = src.output_labels.get(e.out_index, f"#{e.out_index}")
        else:
            e.label = e.kind.replace("ai_", "")
    pts = {(n.x, n.y) for n in nodes}
    auto = len(pts) < len(nodes) and len(nodes) > 1
    graph = Graph(wf.get("name") or Path(source).stem, nodes, notes, edges, warnings, auto)
    if auto:
        _auto_layout(graph)
        graph.warnings.append("node positions missing or identical; laid out automatically")
    return graph


def _auto_layout(g: Graph) -> None:
    """Layered left-to-right layout by distance from the nodes with no incoming main edge."""
    incoming = {n.name: 0 for n in g.nodes}
    for e in g.edges:
        incoming[e.dst] += 1
    depth = {n.name: 0 for n in g.nodes if incoming[n.name] == 0} or {g.nodes[0].name: 0}
    changed = True
    for _ in range(len(g.nodes)):
        if not changed:
            break
        changed = False
        for e in g.edges:
            if e.src in depth and depth[e.src] + 1 > depth.get(e.dst, -1) and depth[e.src] + 1 <= len(g.nodes):
                depth[e.dst] = depth[e.src] + 1
                changed = True
    rows: dict[int, int] = {}
    for n in g.nodes:
        d = depth.get(n.name, 0)
        n.x = d * 260.0
        n.y = rows.get(d, 0) * 130.0
        rows[d] = rows.get(d, 0) + 1


def load_graphs(path: str | Path) -> list[Graph]:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise DiagramError(f"cannot read {path}: {exc}") from exc
    except ValueError as exc:
        raise DiagramError(f"{path}: not valid JSON ({exc})") from exc
    items = data if isinstance(data, list) else [data]
    return [_parse_one(w, str(path)) for w in items if isinstance(w, dict)] or _fail(path)


def _fail(path):
    raise DiagramError(f"{path}: nothing that looks like a workflow")
