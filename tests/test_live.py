import json
import os
import re
import subprocess
import sys

import pytest


pytestmark = pytest.mark.live

if not os.environ.get("ARXIV_DATES_LIVE"):
    pytest.skip("Set ARXIV_DATES_LIVE=1 to run live tests.", allow_module_level=True)


def test_cli_live_abs_and_atom() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "arxiv_dates.cli", "https://arxiv.org/abs/2410.21169"],
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(proc.stdout)
    assert data["id"] == "2410.21169"
    assert data["submission_history"]
    assert data["atom"] is not None
    assert re.match(
        r"^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z$",
        data["submission_history"][0]["submitted_utc"],
    )
    assert re.match(
        r"^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z$",
        data["submission_history"][0]["announcement_utc_est"],
    )
    assert re.match(
        r"^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z$",
        data["atom"]["published"],
    )
