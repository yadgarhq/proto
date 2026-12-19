"""AC5: ListAdrs gains statuses, a view and summaries (yadgar/adr/v1/adr.proto)."""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PROTO = ROOT / "yadgar/adr/v1/adr.proto"
PKG = ".yadgar.adr.v1"


@pytest.fixture(scope="module")
def adr_file(tmp_path_factory):
    out = tmp_path_factory.mktemp("img") / "image.json"
    subprocess.run(["buf", "build", "-o", str(out)], cwd=ROOT, check=True)
    files = json.loads(out.read_text())["file"]
    return next(f for f in files if f["name"] == "yadgar/adr/v1/adr.proto")


def _msg(adr_file, name):
    for m in adr_file.get("messageType", []):
        if m["name"] == name:
            return m
    pytest.fail(f"message {name} not in descriptor")


def _field(adr_file, msg, number):
    for f in _msg(adr_file, msg).get("field", []):
        if f["number"] == number:
            return f
    pytest.fail(f"{msg} has no field {number}")


def _comment_text(line):
    lines = PROTO.read_text().splitlines()
    idx = [i for i, ln in enumerate(lines) if ln.strip() == line]
    assert len(idx) == 1, f"line {line!r} found {len(idx)} times"
    parts = []
    i = idx[0] - 1
    while i >= 0 and lines[i].lstrip().startswith("//"):
        parts.append(lines[i].lstrip()[2:].strip())
        i -= 1
    return " ".join(reversed(parts)).lower()


def test_request_statuses_field_5(adr_file):
    # AC5: ListAdrsRequest field 5 statuses, repeated enum AdrStatus
    f = _field(adr_file, "ListAdrsRequest", 5)
    assert f["name"] == "statuses"
    assert f["type"] == "TYPE_ENUM"
    assert f["typeName"] == f"{PKG}.AdrStatus"
    assert f["label"] == "LABEL_REPEATED"


def test_request_view_field_6(adr_file):
    # AC5: ListAdrsRequest field 6 view, optional enum AdrListView, not proto3Optional
    f = _field(adr_file, "ListAdrsRequest", 6)
    assert f["name"] == "view"
    assert f["type"] == "TYPE_ENUM"
    assert f["typeName"] == f"{PKG}.AdrListView"
    assert f["label"] == "LABEL_OPTIONAL"
    assert not f.get("proto3Optional", False)
    # AC5: triangulation, no synthetic oneof for a non-optional field
    assert "oneofIndex" not in f


def test_request_has_exactly_six_fields(adr_file):
    # AC5: triangulation, fields 1-4 stay and 5, 6 are added
    nums = sorted(f["number"] for f in _msg(adr_file, "ListAdrsRequest")["field"])
    assert nums == [1, 2, 3, 4, 5, 6]


def test_response_summaries_field_3(adr_file):
    # AC5: ListAdrsResponse field 3 summaries, repeated AdrSummary
    f = _field(adr_file, "ListAdrsResponse", 3)
    assert f["name"] == "summaries"
    assert f["type"] == "TYPE_MESSAGE"
    assert f["typeName"] == f"{PKG}.AdrSummary"
    assert f["label"] == "LABEL_REPEATED"
    # AC5: triangulation, the response has exactly fields 1-3
    nums = sorted(x["number"] for x in _msg(adr_file, "ListAdrsResponse")["field"])
    assert nums == [1, 2, 3]


def test_enum_adr_list_view_values(adr_file):
    # AC5: enum AdrListView values exactly UNSPECIFIED=0 and SUMMARY=1
    enums = {e["name"]: e for e in adr_file.get("enumType", [])}
    assert "AdrListView" in enums
    got = [(v["name"], v.get("number", 0)) for v in enums["AdrListView"]["value"]]
    assert got == [("ADR_LIST_VIEW_UNSPECIFIED", 0), ("ADR_LIST_VIEW_SUMMARY", 1)]


SUMMARY_FIELDS = [
    (1, "id", "TYPE_STRING", None, "LABEL_OPTIONAL"),
    (2, "version", "TYPE_UINT64", None, "LABEL_OPTIONAL"),
    (3, "number", "TYPE_UINT32", None, "LABEL_OPTIONAL"),
    (4, "title", "TYPE_STRING", None, "LABEL_OPTIONAL"),
    (5, "status", "TYPE_ENUM", f"{PKG}.AdrStatus", "LABEL_OPTIONAL"),
    (6, "decided_on", "TYPE_STRING", None, "LABEL_OPTIONAL"),
    (7, "subsystem", "TYPE_STRING", None, "LABEL_OPTIONAL"),
    (8, "supersedes_numbers", "TYPE_UINT32", None, "LABEL_REPEATED"),
    (9, "superseded_by_numbers", "TYPE_UINT32", None, "LABEL_REPEATED"),
    (10, "legacy_supersedes", "TYPE_STRING", None, "LABEL_REPEATED"),
]


@pytest.mark.parametrize("number,name,typ,type_name,label", SUMMARY_FIELDS)
def test_adr_summary_field(adr_file, number, name, typ, type_name, label):
    # AC5: AdrSummary field table
    f = _field(adr_file, "AdrSummary", number)
    assert f["name"] == name
    assert f["type"] == typ
    assert f.get("typeName") == type_name
    assert f["label"] == label


def test_adr_summary_has_exactly_ten_fields(adr_file):
    # AC5: AdrSummary has 10 fields in all
    nums = sorted(f["number"] for f in _msg(adr_file, "AdrSummary")["field"])
    assert nums == list(range(1, 11))


def test_list_request_comment_states_page_size_is_a_maximum():
    # AC5: comment above `message ListAdrsRequest {` holds 'page_size is a maximum'
    assert "page_size is a maximum" in _comment_text("message ListAdrsRequest {")
