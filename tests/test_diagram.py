import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from n8n_workflow_diagram import mermaid, svg
from n8n_workflow_diagram.cli import main
from n8n_workflow_diagram.model import DiagramError, load_graphs

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "kitchen-sink.json"
EXAMPLES = sorted((ROOT / "examples").glob("*.json"))


def graph(path=FIX):
    return load_graphs(path)[0]


def wf(tmp_path, nodes, connections, name="t"):
    p = tmp_path / "w.json"
    p.write_text(json.dumps({"name": name, "nodes": nodes, "connections": connections}))
    return p


def node(name, t="n8n-nodes-base.noOp", pos=(0, 0), **kw):
    return {"name": name, "type": t, "typeVersion": 1, "position": list(pos), "parameters": {}, **kw}


def link(a, b, idx=0, kind="main"):
    return {a: {kind: [[] for _ in range(idx)] + [[{"node": b, "type": kind, "index": 0}]]}}


def test_nodes_notes_and_edges_are_read():
    g = graph()
    assert len(g.nodes) == 9 and len(g.notes) == 1
    assert {e.kind for e in g.edges} == {"main", "ai_languageModel", "ai_tool"}


def test_categories():
    cats = {n.name: n.category for n in graph().nodes}
    assert cats["Agent"] == "ai" and cats["Route"] == "flow" and cats["Call API"] == "http"
    assert cats['Chat "trigger" <&>'] == "trigger" and cats["Old step"] == "code"


def test_output_labels_from_n8n_definitions():
    labels = {(e.src, e.dst): e.label for e in graph().edges}
    assert labels[("Route", "Each item")] == "urgent"
    assert labels[("Route", "Done")] == "normal"
    assert labels[("Each item", "Done")] == "done" and labels[("Each item", "Call API")] == "loop"
    assert labels[("Call API", "Done")] == "error" and labels[("Call API", "Each item")] == "success"
    assert labels[("OpenAI model", "Agent")] == "languageModel"


def test_if_node_true_false(tmp_path):
    p = wf(tmp_path, [node("If", "n8n-nodes-base.if"), node("A"), node("B")],
           {"If": {"main": [[{"node": "A", "type": "main", "index": 0}], [{"node": "B", "type": "main", "index": 0}]]}})
    assert [e.label for e in graph(p).edges] == ["true", "false"]


def test_unlabelled_extra_output_gets_index(tmp_path):
    p = wf(tmp_path, [node("X"), node("A"), node("B")],
           {"X": {"main": [[{"node": "A", "type": "main", "index": 0}], [{"node": "B", "type": "main", "index": 0}]]}})
    assert [e.label for e in graph(p).edges] == ["#0", "#1"]


def test_single_output_has_no_label(tmp_path):
    p = wf(tmp_path, [node("X"), node("A", pos=(200, 0))], link("X", "A"))
    assert graph(p).edges[0].label == ""


def test_parameters_and_urls_never_reach_output():
    g = graph()
    for text in (svg.render(g, show_notes=True), mermaid.render(g)):
        assert "hunter2" not in text and "internal.example" not in text and "This explains" not in text.replace("Overview", "")


def test_svg_is_valid_xml_and_escapes_names():
    text = svg.render(graph())
    root = ET.fromstring(text)
    assert root.tag.endswith("svg")
    assert 'Chat "trigger" <&>' in "".join(root.itertext())


def test_svg_notes_are_optional():
    g = graph()
    assert "Overview" not in "".join(ET.fromstring(svg.render(g)).itertext())
    assert "Overview" in "".join(ET.fromstring(svg.render(g, show_notes=True)).itertext())


def test_svg_marks_disabled_and_ai_edges():
    text = svg.render(graph())
    assert 'opacity="0.45"' in text and "(disabled)" in text
    assert text.count('stroke-dasharray="6 4"') == 2


def test_svg_one_path_per_edge_and_one_box_per_node():
    g = graph()
    text = svg.render(g)
    assert text.count("marker-end") == len(g.edges)
    assert text.count('rx="8"') == len(g.nodes)


def test_mermaid_shapes_and_edges():
    text = mermaid.render(graph())
    assert text.startswith("flowchart LR")
    assert '(["Chat #quot;trigger#quot; #lt;#amp;#gt;"])' in text
    assert re.search(r'n4\{"Route"\}', text)
    assert text.count("-.->") == 2
    assert '|"urgent"|' in text


def test_mermaid_markdown_fence_and_direction():
    md = mermaid.markdown(graph(), "TD")
    assert md.startswith("```mermaid\nflowchart TD") and md.endswith("```\n")


def test_auto_layout_when_positions_missing(tmp_path):
    p = wf(tmp_path, [node("A"), node("B"), node("C")], {**link("A", "B"), **link("B", "C")})
    g = graph(p)
    assert g.auto_layout and [n.x for n in g.nodes] == [0, 260, 520]
    assert any("laid out automatically" in w for w in g.warnings)


def test_missing_nodes_in_connections_warn_not_crash(tmp_path):
    p = wf(tmp_path, [node("A")], {**link("A", "Ghost"), **link("Nobody", "A")})
    g = graph(p)
    assert g.edges == [] and len(g.warnings) == 2


def test_list_of_workflows(tmp_path):
    p = tmp_path / "many.json"
    one = {"name": "one", "nodes": [node("A")], "connections": {}}
    p.write_text(json.dumps([one, {**one, "name": "two"}]))
    assert [g.name for g in load_graphs(p)] == ["one", "two"]


@pytest.mark.parametrize("content,msg", [("{bad", "not valid JSON"), ('{"a": 1}', "no 'nodes'"), ('{"nodes": []}', "no nodes"), ("[]", "nothing")])
def test_bad_input(tmp_path, content, msg):
    p = tmp_path / "x.json"
    p.write_text(content)
    with pytest.raises(DiagramError, match=msg):
        load_graphs(p)


def test_cli_formats_by_extension_and_stdout(tmp_path, capsys):
    assert main([str(FIX), "-o", str(tmp_path / "a.svg")]) == 0
    assert (tmp_path / "a.svg").read_text().startswith("<svg")
    assert main([str(FIX), "-o", str(tmp_path / "a.mmd")]) == 0
    assert (tmp_path / "a.mmd").read_text().startswith("flowchart")
    assert main([str(FIX), "-o", str(tmp_path / "a.md")]) == 0
    assert (tmp_path / "a.md").read_text().startswith("```mermaid")
    capsys.readouterr()
    assert main([str(FIX), "--format", "mermaid"]) == 0
    assert capsys.readouterr().out.startswith("flowchart LR")


def test_cli_folder_input_writes_one_file_per_workflow(tmp_path):
    for i in range(2):
        d = tmp_path / f"t{i}"
        d.mkdir()
        (d / "workflow.json").write_text(FIX.read_text())
    out = tmp_path / "out"
    assert main([str(tmp_path), "-o", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["t0.svg", "t1.svg"]


def test_cli_check_mode(tmp_path, capsys):
    out = tmp_path / "d.svg"
    assert main([str(FIX), "-o", str(out), "--check"]) == 1
    assert "STALE" in capsys.readouterr().out
    main([str(FIX), "-o", str(out)])
    assert main([str(FIX), "-o", str(out), "--check"]) == 0
    out.write_text("old")
    assert main([str(FIX), "-o", str(out), "--check"]) == 1


def test_cli_errors(tmp_path, capsys):
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(FIX), str(FIX), "-o", str(tmp_path / "x.svg")]) == 2
    assert main([str(tmp_path)]) == 2  # empty folder


def test_output_is_deterministic():
    assert svg.render(graph()) == svg.render(graph())
    assert mermaid.render(graph()) == mermaid.render(graph())


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_real_templates_render(path):
    g = graph(path)
    assert g.edges and not g.warnings
    ET.fromstring(svg.render(g))
    assert mermaid.render(g).count("-->") >= len(g.edges)


def test_shipped_diagrams_are_up_to_date():
    for path in EXAMPLES:
        assert main([str(path), "-o", str(ROOT / "docs" / (path.stem + ".svg")), "--check"]) == 0
