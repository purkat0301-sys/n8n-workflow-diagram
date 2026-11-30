import re
import shutil
from pathlib import Path

import pytest

from n8n_workflow_diagram import svg
from n8n_workflow_diagram.cli import main
from n8n_workflow_diagram.model import load_graphs

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "kitchen-sink.json"


def size(text):
    m = re.search(r'<svg [^>]*width="(\d+)" height="(\d+)" viewBox="0 0 (\d+) (\d+)"', text)
    return tuple(int(x) for x in m.groups())


def test_scale_changes_display_size_not_drawing():
    g = load_graphs(FIX)[0]
    w, h, vw, vh = size(svg.render(g))
    assert (w, h) == (vw, vh)
    w2, h2, vw2, vh2 = size(svg.render(g, scale=0.5))
    assert (vw2, vh2) == (vw, vh) and w2 == round(w * 0.5) and h2 == round(h * 0.5)


def test_max_width_shrinks_only_wide_diagrams():
    g = load_graphs(FIX)[0]
    w, h, _, _ = size(svg.render(g))
    w2, h2, _, _ = size(svg.render(g, max_width=w // 2))
    assert w2 == w // 2 and abs(h2 - h * (w // 2) / w) <= 1
    assert size(svg.render(g, max_width=w * 3))[:2] == (w, h)
    assert svg.display_size(1000, 400, scale=2.0, max_width=1500) == (1500, 600)
    with pytest.raises(ValueError):
        svg.display_size(10, 10, scale=0)


def test_cli_rejects_bad_scale_and_beside_with_output(tmp_path):
    for args in (["--scale", "0"], ["--max-width", "-5"], ["--beside", "-o", str(tmp_path / "x.svg")]):
        with pytest.raises(SystemExit) as e:
            main([str(FIX), *args])
        assert e.value.code == 2


def _repo(tmp_path):
    shutil.copy(FIX, tmp_path / "flow.json")
    (tmp_path / "package.json").write_text('{"name": "not-a-workflow"}', encoding="utf-8")
    return tmp_path


def test_hook_mode_writes_beside_skips_non_workflows_and_reports_changes(tmp_path, capsys):
    d = _repo(tmp_path)
    args = [str(d / "flow.json"), str(d / "package.json"), "--beside", "--skip-invalid", "--exit-code"]
    assert main(args) == 1  # created a diagram
    assert (d / "flow.svg").exists() and not (d / "package.svg").exists()
    out = capsys.readouterr()
    assert "created or updated" in out.out and "skip" in out.err
    mtime = (d / "flow.svg").stat().st_mtime_ns
    assert main(args) == 0  # nothing to do the second time, file untouched
    assert (d / "flow.svg").stat().st_mtime_ns == mtime
    assert main([str(d / "flow.json"), "--beside", "--check"]) == 0
    (d / "flow.svg").write_text("old", encoding="utf-8")
    assert main([str(d / "flow.json"), "--beside", "--skip-invalid", "--check"]) == 1
    assert (d / "flow.svg").read_text(encoding="utf-8") == "old"  # --check never writes


def test_single_input_beside_writes_file_not_stdout(tmp_path, capsys):
    d = _repo(tmp_path)
    assert main([str(d / "flow.json"), "--beside"]) == 0
    assert (d / "flow.svg").read_text(encoding="utf-8").startswith("<svg")
    assert "<svg" not in capsys.readouterr().out


def test_without_skip_invalid_a_non_workflow_is_an_error(tmp_path):
    d = _repo(tmp_path)
    assert main([str(d / "package.json"), "--beside"]) == 2


def test_hook_manifest_matches_cli_flags():
    text = (ROOT / ".pre-commit-hooks.yaml").read_text(encoding="utf-8")
    entries = re.findall(r"entry: (.+)", text)
    assert len(entries) == 2
    from n8n_workflow_diagram.cli import build_parser
    known = {o for a in build_parser()._actions for o in a.option_strings}
    for e in entries:
        prog, *flags = e.split()
        assert prog == "n8n-workflow-diagram" and set(flags) <= known
    action = (ROOT / "examples" / "github-actions" / "n8n-diagrams.yml").read_text(encoding="utf-8")
    assert "--check" in action and "uses: actions/checkout@" in action
