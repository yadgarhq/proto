"""AC10: README package table gains one row for yadgar/adrapi/v1."""

import re
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"


def _table_rows():
    lines = README.read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if re.match(r"^##\s+What is here\s*$", ln))
    i = start + 1
    while i < len(lines) and not lines[i].lstrip().startswith("|"):
        i += 1
    table = []
    while i < len(lines) and lines[i].lstrip().startswith("|"):
        table.append(lines[i].strip())
        i += 1
    rows = []
    for ln in table:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        rows.append(cells)
    # drop header (first) and separator (second)
    assert len(rows) >= 2
    assert all(re.fullmatch(r":?-+:?", c) for c in rows[1])
    return rows[2:]


def test_table_has_thirteen_data_rows():
    # AC10: 13 data rows
    assert len(_table_rows()) == 13


def test_exactly_one_adrapi_row_with_planned_contents():
    # AC10: exactly one adrapi row, planned Contents text
    rows = [r for r in _table_rows() if r[0] == "`yadgar/adrapi/v1`"]
    assert len(rows) == 1
    assert rows[0][1] == "`AdrService` — the logic API over `AdrDbService`, served by `adr`"


def test_adrapi_row_directly_after_adr_row():
    # AC10: adrapi index = adr index + 1
    firsts = [r[0] for r in _table_rows()]
    assert firsts.count("`yadgar/adr/v1`") == 1
    assert "`yadgar/adrapi/v1`" in firsts
    assert firsts.index("`yadgar/adrapi/v1`") == firsts.index("`yadgar/adr/v1`") + 1


def test_task_row_follows_adrapi_row():
    # AC10: triangulation — row inserted between adr and task neighbours
    firsts = [r[0] for r in _table_rows()]
    i = firsts.index("`yadgar/adr/v1`")
    assert firsts[i + 1] == "`yadgar/adrapi/v1`"
    assert firsts[i + 2] == "`yadgar/task/v1`"
