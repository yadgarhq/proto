"""AC4: the five shipped AdrDbService RPCs keep their signatures."""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ADR_FILE = "yadgar/adr/v1/adr.proto"


@pytest.fixture(scope="module")
def methods(tmp_path_factory):
    out = tmp_path_factory.mktemp("image") / "image.json"
    subprocess.run(["buf", "build", "-o", str(out)], cwd=ROOT, check=True)
    image = json.loads(out.read_text())
    files = [f for f in image["file"] if f["name"] == ADR_FILE]
    assert len(files) == 1
    services = [s for s in files[0]["service"] if s["name"] == "AdrDbService"]
    assert len(services) == 1
    return services[0]["method"]


def _method(methods, name):
    found = [m for m in methods if m["name"] == name]
    assert len(found) == 1, f"no single method {name}"
    return found[0]


def test_create_adr_signature(methods):
    # AC4: CreateAdr takes CreateAdrRequest, returns CreateAdrResponse, not streaming
    m = _method(methods, "CreateAdr")
    assert m["inputType"] == ".yadgar.adr.v1.CreateAdrRequest"
    assert m["outputType"] == ".yadgar.adr.v1.CreateAdrResponse"
    assert m.get("clientStreaming", False) is False
    assert m.get("serverStreaming", False) is False


@pytest.mark.parametrize("name", ["UpdateAdr", "GetAdr", "ListAdrs", "DeleteAdr"])
def test_other_shipped_rpc_signatures(methods, name):
    # AC4: each of the other four takes <Name>Request, returns <Name>Response, not streaming
    m = _method(methods, name)
    assert m["inputType"] == f".yadgar.adr.v1.{name}Request"
    assert m["outputType"] == f".yadgar.adr.v1.{name}Response"
    assert m.get("clientStreaming", False) is False
    assert m.get("serverStreaming", False) is False
