"""AC2: the shipped adr/v1 fields stay unchanged (guard)."""

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG = "yadgar.adr.v1"


def _build(tmp_path):
    out = tmp_path / "image.json"
    proc = subprocess.run(
        ["buf", "build", "-o", str(out)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(out.read_text())


def _fields(image, message):
    for f in image["file"]:
        if f.get("package") != PKG:
            continue
        for m in f.get("messageType", []):
            if m["name"] == message:
                return {fld["number"]: fld for fld in m.get("field", [])}
    raise AssertionError(f"message {message} not found in {PKG}")


def _check(fields, number, name, ftype, label, type_name=None):
    assert number in fields, f"field {number} missing"
    fld = fields[number]
    assert fld["name"] == name
    assert fld["type"] == ftype
    assert fld.get("label", "LABEL_OPTIONAL") == label
    if type_name is not None:
        assert fld["typeName"] == type_name


OPT = "LABEL_OPTIONAL"
REP = "LABEL_REPEATED"
STR = "TYPE_STRING"

# (number, name, type, label, typeName)
ADR_SHIPPED = [
    (1, "meta", "TYPE_MESSAGE", OPT, ".yadgar.common.v1.Meta"),
    (16, "number", "TYPE_UINT32", OPT, None),
    (17, "title", STR, OPT, None),
    (18, "status", "TYPE_ENUM", OPT, ".yadgar.adr.v1.AdrStatus"),
    (19, "decision", STR, OPT, None),
    (20, "context", STR, OPT, None),
    (21, "consequences", STR, OPT, None),
    (22, "alternatives_rejected", STR, REP, None),
    (23, "supersedes", STR, REP, None),
]


def test_adr_meta_field_1(tmp_path):
    # AC2: Adr field 1 is 'meta', TYPE_MESSAGE .yadgar.common.v1.Meta, optional
    fields = _fields(_build(tmp_path), "Adr")
    _check(fields, *ADR_SHIPPED[0][:4], type_name=ADR_SHIPPED[0][4])


def test_adr_fields_16_to_18(tmp_path):
    # AC2: Adr 16 number uint32, 17 title string, 18 status enum AdrStatus
    fields = _fields(_build(tmp_path), "Adr")
    for number, name, ftype, label, tn in ADR_SHIPPED[1:4]:
        _check(fields, number, name, ftype, label, tn)


def test_adr_fields_19_to_23(tmp_path):
    # AC2: Adr 19-21 optional strings; 22 and 23 repeated strings
    fields = _fields(_build(tmp_path), "Adr")
    for number, name, ftype, label, tn in ADR_SHIPPED[4:]:
        _check(fields, number, name, ftype, label, tn)


def test_list_adrs_request_fields_1_to_4(tmp_path):
    # AC2: ListAdrsRequest 1 scope, 2 optional status, 3 page_size, 4 page_token
    fields = _fields(_build(tmp_path), "ListAdrsRequest")
    _check(fields, 1, "scope", "TYPE_MESSAGE", OPT, ".yadgar.common.v1.Scope")
    _check(fields, 2, "status", "TYPE_ENUM", OPT, ".yadgar.adr.v1.AdrStatus")
    assert fields[2].get("proto3Optional") is True
    _check(fields, 3, "page_size", "TYPE_INT32", OPT)
    _check(fields, 4, "page_token", STR, OPT)


def test_list_adrs_response_fields_1_to_2(tmp_path):
    # AC2: ListAdrsResponse 1 adrs repeated Adr, 2 next_page_token string
    fields = _fields(_build(tmp_path), "ListAdrsResponse")
    _check(fields, 1, "adrs", "TYPE_MESSAGE", REP, ".yadgar.adr.v1.Adr")
    _check(fields, 2, "next_page_token", STR, OPT)


def test_shipped_field_set_is_unchanged_subset(tmp_path):
    # AC2 property: every shipped (number, name, type, label) is still present
    # unchanged; extra fields added later are not asserted on.
    image = _build(tmp_path)
    shipped = {
        "Adr": [(n, nm, t, lb) for n, nm, t, lb, _ in ADR_SHIPPED],
        "ListAdrsRequest": [
            (1, "scope", "TYPE_MESSAGE", OPT),
            (2, "status", "TYPE_ENUM", OPT),
            (3, "page_size", "TYPE_INT32", OPT),
            (4, "page_token", STR, OPT),
        ],
        "ListAdrsResponse": [
            (1, "adrs", "TYPE_MESSAGE", REP),
            (2, "next_page_token", STR, OPT),
        ],
    }
    for message, rows in shipped.items():
        fields = _fields(image, message)
        actual = {
            (n, f["name"], f["type"], f.get("label", OPT))
            for n, f in fields.items()
        }
        assert set(rows) <= actual, (message, set(rows) - actual)
