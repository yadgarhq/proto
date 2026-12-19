"""AC8: buf breaking passes against v1.0.0 and the newest reachable tag."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _run(argv):
    return subprocess.run(argv, cwd=ROOT, capture_output=True, text=True)


def _git_dir():
    res = _run(["git", "rev-parse", "--git-common-dir"])
    assert res.returncode == 0, res.stderr
    return str((ROOT / res.stdout.strip()).resolve())


def test_buf_breaking_against_v1_0_0():
    # AC8: buf breaking --against <git>#tag=v1.0.0 exits 0
    res = _run(["buf", "breaking", "--against", _git_dir() + "#tag=v1.0.0"])
    assert res.returncode == 0, res.stdout + res.stderr


def test_buf_breaking_against_newest_reachable_tag():
    # AC8: buf breaking --against <git>#tag=<git describe --tags --abbrev=0> exits 0
    desc = _run(["git", "describe", "--tags", "--abbrev=0"])
    # AC8: no reachable tag -> the test fails, never skips
    assert desc.returncode == 0, desc.stderr
    tag = desc.stdout.strip()
    assert tag != ""
    res = _run(["buf", "breaking", "--against", _git_dir() + "#tag=" + tag])
    assert res.returncode == 0, res.stdout + res.stderr
