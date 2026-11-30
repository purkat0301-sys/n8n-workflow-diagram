"""SVG renderer. Uses the node positions stored in the workflow, so the picture matches the n8n canvas."""

from __future__ import annotations

import re
import textwrap
from xml.sax.saxutils import escape, quoteattr

from .model import Graph, Node

NODE_W, NODE_H = 176, 60
MARGIN, TOP = 40, 64
COLORS = {
    "trigger": "#ff6d5a", "flow": "#3b82f6", "code": "#f59e0b", "data": "#8b5cf6",
    "http": "#64748b", "ai": "#ec4899", "app": "#10b981",
}
FONT = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


def _wrap(text: str, width: int, lines: int) -> list[str]:
    parts = textwrap.wrap(text, width, break_long_words=True) or [""]
    if len(parts) > lines:
        parts = parts[:lines]
        parts[-1] = parts[-1][: width - 1] + "\u2026"
    return parts


def _port_y(node: Node, index: int) -> float:
    n = max(node.outputs, 1)
    if n == 1:
        return NODE_H / 2
    return 12 + index * (NODE_H - 24) / (n - 1)


def _heading(text: str) -> str:
    for line in text.splitlines():
        line = re.sub(r"[#*_`>\[\]]", "", line).strip()
        if line:
            return line
    return "note"


def display_size(width: int, height: int, scale: float = 1.0, max_width: int | None = None) -> tuple[int, int]:
    """Size the SVG is shown at. The drawing (viewBox) is unchanged, so it stays sharp at any size."""
    if scale <= 0:
        raise ValueError("scale must be greater than 0")
    if max_width is not None and max_width <= 0:
        raise ValueError("max width must be greater than 0")
    if max_width and width * scale > max_width:
        scale = max_width / width
    return max(1, round(width * scale)), max(1, round(height * scale))


def render(graph: Graph, show_notes: bool = False, title: str | None = None,
           scale: float = 1.0, max_width: int | None = None) -> str:
    nodes = graph.nodes
    min_x = min([n.x for n in nodes] + ([m.x for m in graph.notes] if show_notes else []))
    min_y = min([n.y for n in nodes] + ([m.y for m in graph.notes] if show_notes else []))
    pos = {n.name: (MARGIN + n.x - min_x, TOP + n.y - min_y) for n in nodes}
    max_x = max(x for x, _ in pos.values()) + NODE_W
    max_y = max(y for _, y in pos.values()) + NODE_H
    if show_notes:
        for m in graph.notes:
            max_x = max(max_x, MARGIN + m.x - min_x + m.w)
            max_y = max(max_y, TOP + m.y - min_y + m.h)
    width, height = int(max_x + MARGIN + 50), int(max_y + MARGIN + 18)
    heading = title if title is not None else graph.name
    shown_w, shown_h = display_size(width, height, scale, max_width)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{shown_w}" height="{shown_h}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label={quoteattr("n8n workflow: " + graph.name)}>',
        "<defs>"
        '<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">'
        '<path d="M0 0 L10 5 L0 10 z" fill="#8a94a6"/></marker></defs>',
        f'<rect width="{width}" height="{height}" fill="#f8fafc"/>',
        f'<text x="{MARGIN}" y="34" font-family="{FONT}" font-size="20" font-weight="bold" fill="#1e293b">{escape(heading)}</text>',
    ]
    if show_notes:
        for m in graph.notes:
            x, y = MARGIN + m.x - min_x, TOP + m.y - min_y
            out.append(f'<rect x="{x}" y="{y}" width="{m.w}" height="{m.h}" rx="6" fill="#fef9c3" stroke="#eab308" stroke-dasharray="4 3"/>')
            out.append(f'<text x="{x + 10}" y="{y + 22}" font-family="{FONT}" font-size="13" font-weight="bold" fill="#713f12">'
                       f'{escape(_wrap(_heading(m.text), max(int(m.w / 8), 8), 1)[0])}</text>')
    for e in graph.edges:
        sx, sy = pos[e.src]
        dx, dy = pos[e.dst]
        src = next(n for n in nodes if n.name == e.src)
        if e.kind != "main":
            # sub-nodes (models, tools, memory) hang below their parent: top of the sub-node to bottom of the parent
            if sy >= dy:
                x1, y1, x2, y2 = sx + NODE_W / 2, sy, dx + NODE_W / 2, dy + NODE_H
            else:
                x1, y1, x2, y2 = sx + NODE_W / 2, sy + NODE_H, dx + NODE_W / 2, dy
            pull = max(30.0, abs(y2 - y1) / 2)
            sign = -1 if y2 < y1 else 1
            path = f"M{x1:.1f} {y1:.1f} C{x1:.1f} {y1 + sign * pull:.1f} {x2:.1f} {y2 - sign * pull:.1f} {x2:.1f} {y2:.1f}"
            out.append(f'<path d="{path}" fill="none" stroke="#c026d3" stroke-width="2" stroke-dasharray="6 4" marker-end="url(#arrow)"/>')
            if e.label:
                out.append(f'<text x="{(x1 + x2) / 2 + 6:.1f}" y="{(y1 + y2) / 2:.1f}" font-family="{FONT}" font-size="11" fill="#86198f" '
                           f'stroke="#f8fafc" stroke-width="3" paint-order="stroke">{escape(e.label)}</text>')
            continue
        port = _port_y(src, e.out_index)
        x1, y1 = sx + NODE_W, sy + port
        x2, y2 = dx, dy + NODE_H / 2
        pull = max(48.0, abs(x2 - x1) / 2)
        out.append(f'<path d="M{x1:.1f} {y1:.1f} C{x1 + pull:.1f} {y1:.1f} {x2 - pull:.1f} {y2:.1f} {x2:.1f} {y2:.1f}" '
                   f'fill="none" stroke="#8a94a6" stroke-width="2" marker-end="url(#arrow)"/>')
        if e.label:
            lx, ly = x1 + 8, y1 - 5
            out.append(f'<text x="{lx:.1f}" y="{ly:.1f}" font-family="{FONT}" font-size="11" fill="#475569" '
                       f'stroke="#f8fafc" stroke-width="3" paint-order="stroke">{escape(e.label)}</text>')
    for n in nodes:
        x, y = pos[n.name]
        c = COLORS[n.category]
        op = ' opacity="0.45"' if n.disabled else ""
        dash = ' stroke-dasharray="5 4"' if n.disabled else ""
        out.append(f'<g{op}>')
        out.append(f'<rect x="{x}" y="{y}" width="{NODE_W}" height="{NODE_H}" rx="8" fill="#ffffff" stroke="{c}" stroke-width="2"{dash}/>')
        out.append(f'<rect x="{x}" y="{y}" width="7" height="{NODE_H}" rx="3" fill="{c}"/>')
        lines = _wrap(n.name, 21, 2)
        for i, line in enumerate(lines):
            out.append(f'<text x="{x + 16}" y="{y + 22 + i * 15}" font-family="{FONT}" font-size="13" font-weight="bold" '
                       f'fill="#1e293b">{escape(line)}</text>')
        out.append(f'<text x="{x + 16}" y="{y + NODE_H - 9}" font-family="{FONT}" font-size="11" fill="#64748b">'
                   f'{escape(_wrap(n.short + (" (disabled)" if n.disabled else ""), 26, 1)[0])}</text>')
        for i in range(max(n.outputs, 1)):
            out.append(f'<circle cx="{x + NODE_W}" cy="{y + _port_y(n, i):.1f}" r="4" fill="{c}"/>')
        if n.category != "trigger":
            out.append(f'<circle cx="{x}" cy="{y + NODE_H / 2}" r="4" fill="#94a3b8"/>')
        out.append("</g>")
    out.append(f'<text x="{MARGIN}" y="{height - 14}" font-family="{FONT}" font-size="11" fill="#94a3b8">'
               f'{len(nodes)} nodes, {len(graph.edges)} connections. Drawn from workflow.json; parameters are not shown.</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"
