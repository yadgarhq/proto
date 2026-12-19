"""AC6: yadgar/adrapi/v1/adrapi.proto declares AdrService with exactly five RPCs."""

import json
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
ADRAPI_FILE = "yadgar/adrapi/v1/adrapi.proto"
EXPECTED_METHODS = {"CreateAdr", "ReadAdr", "FindAdrs", "EditAdr", "TransitionAdr"}


@pytest.fixture
def descriptor(tmp_path):
    image = tmp_path / "image.json"
    result = subprocess.run(
        ["buf", "build", "-o", str(image)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(image.read_text())


def _adrapi_file(descriptor):
    matches = [f for f in descriptor["file"] if f["name"] == ADRAPI_FILE]
    assert len(matches) == 1, f"{ADRAPI_FILE} missing from the built descriptor"
    return matches[0]


def _adr_service(descriptor):
    services = _adrapi_file(descriptor).get("service", [])
    named = [s for s in services if s["name"] == "AdrService"]
    assert len(named) == 1
    return named[0]


def test_file_package_and_single_service(descriptor):
    # AC6: file exists, package yadgar.adrapi.v1, exactly one service AdrService
    f = _adrapi_file(descriptor)
    assert f["package"] == "yadgar.adrapi.v1"
    assert [s["name"] for s in f.get("service", [])] == ["AdrService"]


def test_method_names_are_exactly_the_five(descriptor):
    # AC6: method names exactly {CreateAdr, ReadAdr, FindAdrs, EditAdr, TransitionAdr}
    methods = _adr_service(descriptor).get("method", [])
    names = [m["name"] for m in methods]
    assert len(names) == 5
    assert set(names) == EXPECTED_METHODS


def test_each_method_maps_request_to_response_unary(descriptor):
    # AC6: inputType/outputType are .yadgar.adrapi.v1.<Name>Request/Response, not streaming
    methods = {m["name"]: m for m in _adr_service(descriptor).get("method", [])}
    assert set(methods) == EXPECTED_METHODS
    for name in sorted(EXPECTED_METHODS):
        m = methods[name]
        assert m["inputType"] == f".yadgar.adrapi.v1.{name}Request"
        assert m["outputType"] == f".yadgar.adrapi.v1.{name}Response"
        assert not m.get("clientStreaming", False)
        assert not m.get("serverStreaming", False)


def test_request_and_response_messages_exist_for_each_method(descriptor):
    # AC6: triangulation, each referenced type is a message in the same file
    f = _adrapi_file(descriptor)
    message_names = {m["name"] for m in f.get("messageType", [])}
    for name in sorted(EXPECTED_METHODS):
        assert f"{name}Request" in message_names
        assert f"{name}Response" in message_names


def test_no_delete_or_update_method(descriptor):
    # AC6 refusal: no DeleteAdr or UpdateAdr on AdrService
    names = {m["name"] for m in _adr_service(descriptor).get("method", [])}
    assert "DeleteAdr" not in names
    assert "UpdateAdr" not in names
