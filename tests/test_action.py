import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None, reason="requires Unix bash")
def test_action_emits_junit_and_existing_outputs(tmp_path):
    action = yaml.safe_load((ROOT / "action.yml").read_text(encoding="utf-8"))
    assert action["outputs"]["junit"]["value"] == "${{ steps.run.outputs.junit }}"

    before = tmp_path / "before.csv"
    after = tmp_path / "after.csv"
    before.write_text("id,amount\n1,20\n", encoding="utf-8")
    after.write_text("id\n1\n", encoding="utf-8")
    config = tmp_path / "pipeverify.yml"
    config.write_text(yaml.safe_dump({
        "tables": [{"name": "sales", "before": str(before), "after": str(after)}],
    }), encoding="utf-8")

    # Run the action's shell with the same CLI installed for this test environment.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    cli = bin_dir / "pipeverify"
    cli.write_text('#!/bin/sh\nexec "$PIPEVERIFY_PYTHON" -m pipeverify "$@"\n', encoding="utf-8")
    cli.chmod(0o755)
    runner_temp = tmp_path / "runner temp"
    runner_temp.mkdir()
    output = tmp_path / "github-output"
    env = {
        **os.environ,
        "PATH": os.pathsep.join((str(bin_dir), str(Path(sys.executable).parent), os.environ["PATH"])),
        "PIPEVERIFY_PYTHON": sys.executable,
        "IN_CONFIG": str(config),
        "IN_EXPLAIN": "false",
        "RUNNER_TEMP": str(runner_temp),
        "GITHUB_OUTPUT": str(output),
    }
    run_step, = (step for step in action["runs"]["steps"] if step.get("id") == "run")
    result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", run_step["run"]],
                            cwd=ROOT, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr

    values = dict(line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines())
    assert values["verdict"] == "block"
    assert Path(values["report"]).is_file()
    assert Path(values["json"]).is_file()
    junit = ET.parse(values["junit"]).getroot()
    assert junit.tag == "testsuites"
    assert int(junit.attrib["failures"]) > 0
