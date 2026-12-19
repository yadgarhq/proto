"""AC3: AdrDbService declares six RPCs, including TransitionAdr."""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILE = "yadgar/adr/v1/adr.proto"
PKG = "yadgar.adr.v1"


@pytest.fixture
def adr_file(tmp_path):
    image = tmp_path / "image.json"
    subprocess.run(
        ["buf", "build", "-o", str(image)],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(image.read_text())
    matches = [f for f in data["file"] if f["name"] == FILE]
    assert len(matches) == 1
    return matches[0]


def _service(adr_file):
    services = [s for s in adr_file["service"] if s["name"] == "AdrDbService"]
    assert len(services) == 1
    return services[0]


def _method(adr_file, name):
    found = [m for m in _service(adr_file)["method"] if m["name"] == name]
    assert len(found) == 1, f"method {name} missing from AdrDbService"
    return found[0]


def _fields(adr_file, message):
    found = [m for m in adr_file["messageType"] if m["name"] == message]
    assert len(found) == 1, f"message {message} missing"
    return {f["number"]: f for f in found[0].get("field", [])}


def _shape(f):
    return (
        f["name"],
        f["type"],
        f.get("typeName"),
        f.get("label", "LABEL_OPTIONAL"),
    )


def test_method_names_are_exactly_six(adr_file):
    # AC3: method names are exactly the five shipped plus TransitionAdr
    names = [m["name"] for m in _service(adr_file)["method"]]
    assert set(names) == {
        "CreateAdr",
        "UpdateAdr",
        "GetAdr",
        "ListAdrs",
        "DeleteAdr",
        "TransitionAdr",
    }
    # AC3 boundary: 6, not 5 and not 7
    assert len(names) == 6


def test_transition_adr_signature(adr_file):
    # AC3: TransitionAdr input and output types, not streaming
    m = _method(adr_file, "TransitionAdr")
    assert m["inputType"] == f".{PKG}.TransitionAdrRequest"
    assert m["outputType"] == f".{PKG}.TransitionAdrResponse"
    assert not m.get("clientStreaming", False)
    assert not m.get("serverStreaming", False)


def test_transition_request_fields(adr_file):
    fields = _fields(adr_file, "TransitionAdrRequest")
    # AC3: exact field numbers, names and types of TransitionAdrRequest
    assert _shape(fields[1])[:3] == (
        "idempotency",
        "TYPE_MESSAGE",
        ".yadgar.common.v1.Idempotency",
    )
    assert _shape(fields[2])[:3] == (
        "scope",
        "TYPE_MESSAGE",
        ".yadgar.common.v1.Scope",
    )
    assert _shape(fields[3])[:2] == ("id", "TYPE_STRING")
    assert _shape(fields[4])[:2] == ("expect_version", "TYPE_UINT64")
    assert _shape(fields[5])[:3] == ("to", "TYPE_ENUM", f".{PKG}.AdrStatus")
    # AC3 triangulation: no other field numbers, none repeated
    assert sorted(fields) == [1, 2, 3, 4, 5]
    assert all(
        f.get("label", "LABEL_OPTIONAL") == "LABEL_OPTIONAL"
        for f in fields.values()
    )


def test_transition_response_fields(adr_file):
    fields = _fields(adr_file, "TransitionAdrResponse")
    # AC3: exact field numbers, names and types of TransitionAdrResponse
    assert _shape(fields[1])[:3] == (
        "meta",
        "TYPE_MESSAGE",
        ".yadgar.common.v1.Meta",
    )
    assert _shape(fields[2])[:3] == ("from", "TYPE_ENUM", f".{PKG}.AdrStatus")
    assert _shape(fields[3]) == (
        "superseded",
        "TYPE_STRING",
        None,
        "LABEL_REPEATED",
    )
    # AC3 triangulation: exactly three fields, singular ones not repeated
    assert sorted(fields) == [1, 2, 3]
    assert fields[1].get("label", "LABEL_OPTIONAL") == "LABEL_OPTIONAL"
    assert fields[2].get("label", "LABEL_OPTIONAL") == "LABEL_OPTIONAL"
