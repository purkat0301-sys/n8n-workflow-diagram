from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, mermaid, svg
from .model import DiagramError, Graph, load_graphs

EXT_FORMAT = {".svg": "svg", ".mmd": "mermaid", ".mermaid": "mermaid", ".md": "markdown"}


def render(graph: Graph, fmt: str, notes: bool, direction: str) -> str:
    if fmt == "svg":
        return svg.render(graph, show_notes=notes)
    if fmt == "mermaid":
        return mermaid.render(graph, direction)
    return mermaid.markdown(graph, direction)


def _targets(inputs: list[str]) -> list[Path]:
    files: list[Path] = []
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            files += sorted(p.rglob("workflow.json"))
            if not any(p.rglob("workflow.json")):
                files += sorted(p.glob("*.json"))
        else:
            files.append(p)
    return files


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="n8n-workflow-diagram", description="Draw n8n workflow.json files as SVG or Mermaid.")
    p.add_argument("inputs", nargs="+", help="workflow JSON files, or folders (every workflow.json inside)")
    p.add_argument("-o", "--output", help="output file; format follows .svg / .mmd / .md. With several inputs: a folder")
    p.add_argument("--format", choices=["svg", "mermaid", "markdown"], help="output format (default: from -o, else svg)")
    p.add_argument("--notes", action="store_true", help="draw sticky notes (SVG only)")
    p.add_argument("--direction", choices=["LR", "TD"], default="LR", help="Mermaid direction")
    p.add_argument("--check", action="store_true", help="do not write; exit 1 if the output file is missing or out of date")
    p.add_argument("--version", action="version", version=f"n8n-workflow-diagram {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    files = _targets(args.inputs)
    if not files:
        print("error: no workflow files found", file=sys.stderr)
        return 2
    out_arg = Path(args.output) if args.output else None
    fmt = args.format or (EXT_FORMAT.get(out_arg.suffix.lower()) if out_arg and out_arg.suffix else None) or "svg"
    multi = len(files) > 1
    if multi and out_arg and out_arg.suffix:
        print("error: with several inputs, -o must be a folder", file=sys.stderr)
        return 2
    ext = {"svg": ".svg", "mermaid": ".mmd", "markdown": ".md"}[fmt]
    stale = 0
    for f in files:
        try:
            graphs = load_graphs(f)
        except DiagramError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        for g in graphs:
            for w in g.warnings:
                print(f"warning: {f.name}: {w}", file=sys.stderr)
        text = "\n".join(render(g, fmt, args.notes, args.direction) for g in graphs)
        if out_arg is None and not args.check:
            if multi:
                dest = f.with_suffix(ext) if f.name != "workflow.json" else f.with_name("workflow" + ext)
            else:
                sys.stdout.write(text)
                continue
        elif out_arg is None:
            dest = f.with_suffix(ext)
        elif multi or out_arg.suffix == "":
            dest = out_arg / (f.parent.name + ext if f.name == "workflow.json" else f.stem + ext)
        else:
            dest = out_arg
        if args.check:
            if not dest.exists() or dest.read_text(encoding="utf-8") != text:
                stale += 1
                print(f"STALE {dest}")
            else:
                print(f"ok    {dest}")
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            print(f"wrote {dest}", file=sys.stderr if out_arg is None and not multi else sys.stdout)
    if stale:
        print(f"{stale} diagram(s) out of date; rerun without --check")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
