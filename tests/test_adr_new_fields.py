"""AC1: yadgar.adr.v1.Adr gains fields 24-29."""

import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ADR_PROTO = ROOT / "yadgar" / "adr" / "v1" / "adr.proto"
ADR_FILE = "yadgar/adr/v1/adr.proto"


@pytest.fixture(scope="module")
def adr_fields(tmp_path_factory):
    out = tmp_path_factory.mktemp("image") / "image.json"
    subprocess.run(["buf", "build", "-o", str(out)], cwd=ROOT, check=True)
    image = json.loads(out.read_text())
    files = [f for f in image["file"] if f["name"] == ADR_FILE]
    assert len(files) == 1
    msgs = [m for m in files[0]["messageType"] if m["name"] == "Adr"]
    assert len(msgs) == 1
    return msgs[0]["field"]


def _by_number(fields, number):
    found = [f for f in fields if f["number"] == number]
    assert len(found) == 1, f"no single field {number}"
    return found[0]


def _by_name(fields, name):
    found = [f for f in fields if f["name"] == name]
    assert len(found) == 1, f"no single field {name}"
    return found[0]


def _comment_above(decl_regex):
    lines = ADR_PROTO.read_text().splitlines()
    idx = [i for i, ln in enumerate(lines) if re.match(decl_regex, ln)]
    assert len(idx) == 1, f"declaration not found once: {decl_regex}"
    parts = []
    i = idx[0] - 1
    while i >= 0 and lines[i].lstrip().startswith("//"):
        text = lines[i].lstrip()[2:].strip()
        parts.append(text)
        i -= 1
    return " ".join(reversed(parts)).lower()


def test_field_24_rationale(adr_fields):
    # AC1: field 24 is rationale, TYPE_STRING, LABEL_OPTIONAL
    f = _by_number(adr_fields, 24)
    assert (f["name"], f["type"], f["label"]) == (
        "rationale",
        "TYPE_STRING",
        "LABEL_OPTIONAL",
    )


@pytest.mark.parametrize(
    "number,name",
    [(25, "revisit_trigger"), (26, "decided_on"), (27, "subsystem")],
)
def test_fields_25_to_27_singular_strings(adr_fields, number, name):
    # AC1: fields 25, 26, 27 are singular strings with the given names
    f = _by_number(adr_fields, number)
    assert (f["name"], f["type"], f["label"]) == (
        name,
        "TYPE_STRING",
        "LABEL_OPTIONAL",
    )
    # AC1: triangulation, the name maps back to the same number
    assert _by_name(adr_fields, name)["number"] == number


@pytest.mark.parametrize(
    "number,name", [(28, "superseded_by"), (29, "legacy_supersedes")]
)
def test_fields_28_and_29_repeated_strings(adr_fields, number, name):
    # AC1: fields 28 and 29 are repeated strings with the given names
    f = _by_number(adr_fields, number)
    assert (f["name"], f["type"], f["label"]) == (
        name,
        "TYPE_STRING",
        "LABEL_REPEATED",
    )
    # AC1: triangulation, the name maps back to the same number
    assert _by_name(adr_fields, name)["number"] == number


def test_superseded_by_comment_says_output_only():
    # AC1: the comment lines above `repeated string superseded_by = 28;`
    text = _comment_above(r"^\s*repeated string superseded_by = 28;")
    assert "output only" in text


def test_highest_adr_field_number_is_29(adr_fields):
    # AC1: boundary, max field number over Adr is 29
    assert max(f["number"] for f in adr_fields) == 29
