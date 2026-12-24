"""Threshold overrides on the compare command."""
import json

import pytest
from click.testing import CliRunner

from pipeverify.checks import Thresholds
from pipeverify.cli import main


def test_thresholds_change_verdict(tmp_path):
    before = tmp_path / "before.csv"
    after = tmp_path / "after.csv"
    before.write_text("label\n" + "same\n" * 100)
    after.write_text("label\n" + "same\n" * 95)
    args = ["compare", str(before), str(after), "--format", "json"]
    runner = CliRunner()

    default = runner.invoke(main, args)
    assert default.exit_code == 0, default.output
    assert json.loads(default.output)["verdict"] == "review"

    strict = runner.invoke(main, args + ["--threshold", "row_change_block_pct=2"])
    assert strict.exit_code == 1, strict.output
    assert json.loads(strict.output)["verdict"] == "block"

    relaxed = runner.invoke(main, args + [
        "--threshold", "row_change_block_pct=2",
        "--threshold", "row_change_block_pct=20",
        "--threshold", "row_change_review_pct=10",
    ])
    assert relaxed.exit_code == 0, relaxed.output
    assert json.loads(relaxed.output)["verdict"] == "pass"


@pytest.mark.parametrize("override", [
    "unknown=2", "sum_shift_block_pct=abc", "sum_shift_block_pct",
    "sum_shift_block_pct=", "sum_shift_block_pct=nan", "sum_shift_block_pct=inf",
])
def test_invalid_thresholds_list_valid_names_before_reading_data(override):
    result = CliRunner().invoke(main, [
        "compare", "missing-before.csv", "missing-after.csv", "--threshold", override,
    ])
    assert result.exit_code == 2, result.output
    assert "Invalid value for '--threshold'" in result.output
    assert "Valid names:" in result.output
    for name in Thresholds.__dataclass_fields__:
        assert name in result.output
    assert "Traceback" not in result.output
    assert "No such file" not in result.output
