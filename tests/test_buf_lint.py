import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_buf_lint_clean():
    # AC12: `buf lint` at the repo root exits 0 with empty stdout.
    proc = subprocess.run(
        ["buf", "lint"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    assert proc.returncode == 0
    assert proc.stdout == ""
