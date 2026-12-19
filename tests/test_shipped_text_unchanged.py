"""AC9: no shipped text changes in adr/v1 or in its README row."""

import difflib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG = "v1.29.1"
PROTO = "yadgar/adr/v1/adr.proto"


def _old_lines():
    out = subprocess.run(
        ["git", "show", f"{TAG}:{PROTO}"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return out.splitlines()


def _non_comment_removals(old, new):
    bad = []
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    for op, i1, i2, _j1, _j2 in sm.get_opcodes():
        if op in ("delete", "replace"):
            for line in old[i1:i2]:
                s = line.lstrip(" ")
                if s.strip() and not s.startswith("//"):
                    bad.append(line)
    return bad


def test_adr_proto_only_comment_or_blank_lines_removed():
    # AC9: every old line removed or replaced is blank or a // comment
    new = (ROOT / PROTO).read_text().splitlines()
    assert _non_comment_removals(_old_lines(), new) == []


def test_adr_proto_keeps_shipped_code_lines_in_working_file():
    # AC9: triangulation, other shipped code lines of the tag survive in the working file
    text = (ROOT / PROTO).read_text()
    old = _old_lines()
    for shipped in ('package yadgar.adr.v1;', 'message Adr {', 'message CreateAdrRequest {'):
        assert shipped in [ln.strip() for ln in old]
        assert re.search(r"^\s*" + re.escape(shipped) + r"\s*$", text, re.M)


def _readme_row(first_cell):
    text = (ROOT / "README.md").read_text()
    in_section = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_section = line.strip() == "## What is here"
            continue
        if in_section and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells[0] == first_cell:
                return cells
    return None


def test_readme_adr_v1_row_unchanged():
    # AC9: README row for yadgar/adr/v1 is unchanged
    cells = _readme_row("`yadgar/adr/v1`")
    assert cells is not None
    assert cells[1] == "`Adr` + `AdrDbService` — addressed, deliberately no provider"


def test_readme_task_v1_row_triangulation():
    # AC9: triangulation, row lookup by first cell picks the right row
    cells = _readme_row("`yadgar/task/v1`")
    assert cells is not None
    assert cells[1] == "`Task` + `TaskDbService` — addressed"
