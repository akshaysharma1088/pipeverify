import re
import shlex
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml
from click.testing import CliRunner

from pipeverify.cli import main


ROOT = Path(__file__).resolve().parents[1]
CI_FILE = ROOT / "examples" / "gitlab" / ".gitlab-ci.yml"


def test_gitlab_example_runs_each_retail_config_through_cli(tmp_path, monkeypatch):
    ci_config = yaml.safe_load(CI_FILE.read_text(encoding="utf-8"))
    job = ci_config["verify-retail"]
    assert job["artifacts"]["reports"]["junit"] == "reports/*.xml"
    assert job["artifacts"]["paths"] == ["reports/*.xml"]
    assert job["artifacts"]["when"] == "always"

    script = job["script"][-1]
    command_line = re.search(
        r'^\s*(pipeverify run --config "\$config" --junit-out "\$report") \|\| status=1\s*$',
        script,
        re.MULTILINE,
    )
    assert command_line is not None
    command = shlex.split(command_line.group(1))
    assert command == ["pipeverify", "run", "--config", "$config", "--junit-out", "$report"]

    scenarios = sorted((ROOT / "examples" / "retail" / "scenarios").glob("*/pipeverify.yml"))
    assert len(scenarios) == 5
    monkeypatch.chdir(ROOT)
    runner = CliRunner()
    for config in scenarios:
        report = tmp_path / f"{config.parent.name}.xml"
        args = [str(config) if arg == "$config" else str(report) if arg == "$report" else arg
                for arg in command[1:]]
        result = runner.invoke(main, args)
        assert report.is_file(), f"{config}: {result.output}"
        assert ET.parse(report).getroot().tag == "testsuites"
        assert result.exit_code == (0 if config.parent.name in {"1_safe_fix", "5_null_creep"} else 1), (
            f"{config}: {result.output}"
        )
