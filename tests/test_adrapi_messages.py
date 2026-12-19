"""AC7: adrapi/v1 messages carry the drafted fields."""

import json
import pathlib
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROTO = ROOT / "yadgar" / "adrapi" / "v1" / "adrapi.proto"
PKG = ".yadgar.adrapi.v1"


@pytest.fixture(scope="module")
def image(tmp_path_factory):
    out = tmp_path_factory.mktemp("buf") / "image.json"
    subprocess.run(["buf", "build", "-o", str(out)], cwd=ROOT, check=True)
    return json.loads(out.read_text())


def _message(image, full_name):
    pkg, _, name = full_name.lstrip(".").rpartition(".")
    for f in image["file"]:
        if f.get("package") == pkg:
            for m in f.get("messageType", []):
                if m["name"] == name:
                    return m
    pytest.fail(f"message {full_name} not in built descriptor")


def _fields(msg):
    return {f["number"]: f for f in msg.get("field", [])}


def _check(fields, number, name, type_, type_name=None, repeated=False):
    f = fields.get(number)
    assert f is not None, f"field {number} missing"
    assert f["name"] == name
    assert f["type"] == type_
    assert f.get("label", "LABEL_OPTIONAL") == (
        "LABEL_REPEATED" if repeated else "LABEL_OPTIONAL"
    )
    if type_name is not None:
        assert f["typeName"] == type_name


def _comment_text(path, declaration):
    assert path.is_file(), f"{path} does not exist"
    lines = path.read_text().splitlines()
    idx = [i for i, ln in enumerate(lines) if ln.strip() == declaration]
    assert len(idx) == 1, f"declaration {declaration!r} found {len(idx)} times"
    parts = []
    i = idx[0] - 1
    while i >= 0 and lines[i].lstrip(" ").startswith("//"):
        parts.append(lines[i].lstrip(" ")[2:].strip(" "))
        i -= 1
    return " ".join(reversed(parts)).lower()


def test_adrref_comment_says_number_unique_across_estate():
    # AC7: comment above `message AdrRef {` says a number is unique across the estate
    text = _comment_text(PROTO, "message AdrRef {")
    assert "unique across the estate" in text


def test_adrref_oneof_key(image):
    # AC7: AdrRef oneof key holds 1 id string and 2 number uint32, 2 fields in all
    msg = _message(image, PKG + ".AdrRef")
    assert [o["name"] for o in msg.get("oneofDecl", [])] == ["key"]
    fields = _fields(msg)
    assert sorted(fields) == [1, 2]
    _check(fields, 1, "id", "TYPE_STRING")
    _check(fields, 2, "number", "TYPE_UINT32")
    assert fields[1].get("oneofIndex") == 0
    assert fields[2].get("oneofIndex") == 0


def test_adrfields(image):
    # AC7: AdrFields fields 1-12
    fields = _fields(_message(image, PKG + ".AdrFields"))
    assert sorted(fields) == list(range(1, 13))
    _check(fields, 1, "title", "TYPE_STRING")
    _check(fields, 2, "status", "TYPE_ENUM", ".yadgar.adr.v1.AdrStatus")
    for n, name in [(3, "decided_on"), (4, "context"), (5, "decision"), (6, "rationale")]:
        _check(fields, n, name, "TYPE_STRING")
    _check(fields, 7, "alternatives_rejected", "TYPE_STRING", repeated=True)
    for n, name in [(8, "consequences"), (9, "revisit_trigger"), (10, "subsystem")]:
        _check(fields, n, name, "TYPE_STRING")
    _check(fields, 11, "supersedes", "TYPE_MESSAGE", PKG + ".AdrRef", repeated=True)
    _check(fields, 12, "legacy_supersedes", "TYPE_STRING", repeated=True)


def test_read_and_find_messages(image):
    # AC7: ReadAdrResponse, FindAdrsRequest, FindAdrsResponse fields
    read = _fields(_message(image, PKG + ".ReadAdrResponse"))
    _check(read, 1, "adr", "TYPE_MESSAGE", ".yadgar.adr.v1.Adr")
    req = _fields(_message(image, PKG + ".FindAdrsRequest"))
    _check(req, 2, "statuses", "TYPE_ENUM", ".yadgar.adr.v1.AdrStatus", repeated=True)
    resp = _fields(_message(image, PKG + ".FindAdrsResponse"))
    _check(resp, 1, "adrs", "TYPE_MESSAGE", ".yadgar.adr.v1.AdrSummary", repeated=True)
    _check(resp, 2, "next_page_token", "TYPE_STRING")


def test_mask_and_superseded_numbers(image):
    # AC7: EditAdrRequest 6 update_mask; superseded_numbers on Create/Transition responses
    edit = _fields(_message(image, PKG + ".EditAdrRequest"))
    _check(edit, 6, "update_mask", "TYPE_MESSAGE", ".google.protobuf.FieldMask")
    for name in ("CreateAdrResponse", "TransitionAdrResponse"):
        f = _fields(_message(image, f"{PKG}.{name}"))
        _check(f, 3, "superseded_numbers", "TYPE_UINT32", repeated=True)
