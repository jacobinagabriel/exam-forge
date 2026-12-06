import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_data_tracked():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return
    tracked = out.splitlines()
    assert not [f for f in tracked if f.startswith("data/")]
    assert not [f for f in tracked if f.endswith(".pdf")]
