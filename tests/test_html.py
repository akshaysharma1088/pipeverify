"""Standalone HTML reports escape data and compose with existing CLI outputs."""
from html import escape
from html.parser import HTMLParser
import json

from click.testing import CliRunner
import pandas as pd
import pytest
import yaml

from pipeverify.checks import Finding
from pipeverify.cli import main
from pipeverify.core import RunResult, TableResult
from pipeverify.report import to_html


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attributes = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes.extend(attrs)

    def handle_data(self, data):
        self.text.append(data)


def test_html_escapes_all_report_data():
    payload = '<img src=x onerror="alert(1)"> & \'quoted\''
    fields = {name: name + payload for name in
              ('table', 'column', 'value', 'check', 'message', 'error', 'before', 'after', 'stat', 'explanation')}
    result = RunResult(tables=[TableResult(
        name=fields['table'], verdict='block',
        findings=[Finding(fields['check'], 'block', fields['message'], fields['column'],
                          {'examples': [{'key': 1, fields['column']: fields['value']}]}),
                  Finding('keys', 'info', 'Informational finding')],
        stats={fields['stat']: fields['value']}, before=fields['before'], after=fields['after'],
        error=fields['error'])], explanation=fields['explanation'])
    html = to_html(result)
    parser = Elements()
    parser.feed(html)
    assert html.startswith('<!doctype html>')
    assert 'img' not in parser.tags
    assert not any(name in {'src', 'href', 'onerror'} for name, _ in parser.attributes)
    for name in fields:
        assert fields[name] in ''.join(parser.text)
        # JSON metrics quote strings, but the plain-text statistics also include the value.
        assert escape(fields[name], quote=True) in html
    assert 'INFO' in html and 'Informational finding' in html
    assert 'BLOCK' in html and 'Some tables could not be checked' in html


@pytest.mark.parametrize('command', ['compare', 'run'])
def test_cli_html_composes_with_outputs_and_preserves_exit_code(tmp_path, command):
    column = '<column>'
    pd.DataFrame({'id': [1, 2], column: ['old', 'old']}).to_csv(tmp_path / 'before.csv', index=False)
    pd.DataFrame({'id': [1, 2], column: ['<script>alert(1)</script>', 'changed']}).to_csv(
        tmp_path / 'after.csv', index=False)
    if command == 'compare':
        args = ['compare', str(tmp_path / 'before.csv'), str(tmp_path / 'after.csv'),
                '--key', 'id', '--name', '<table>']
    else:
        config = tmp_path / 'config.yml'
        config.write_text(yaml.safe_dump({'tables': [
            {'name': '<table>', 'before': 'before.csv', 'after': 'after.csv', 'key': ['id']},
            {'name': '<error>', 'before': 'missing.csv', 'after': 'after.csv'}]}))
        args = ['run', '--config', str(config)]
    runner = CliRunner()
    baseline = runner.invoke(main, args)
    report = tmp_path / 'report.html'
    json_path, markdown, junit = [tmp_path / name for name in ('report.json', 'report.md', 'report.xml')]
    invocation = runner.invoke(main, args + ['--html-out', str(report), '--json-out', str(json_path),
                                            '--markdown-out', str(markdown), '--junit-out', str(junit)])
    assert invocation.exit_code == baseline.exit_code == 1, invocation.output
    assert 'Verdict: BLOCK' in invocation.output
    html = report.read_text()
    assert '&lt;table&gt;' in html and '&lt;column&gt;' in html
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html
    assert '<script>' not in html
    assert json.loads(json_path.read_text())['verdict'] == 'block'
    assert markdown.read_text().startswith('##') and '<testsuites' in junit.read_text()
    if command == 'run':
        assert '&lt;error&gt;' in html and 'Could not check this table' in html
    assert runner.invoke(main, args + ['--html-out', str(report), '--fail-on', 'never']).exit_code == 0


def test_html_includes_passing_table_without_findings():
    html = to_html(RunResult(tables=[TableResult('unchanged', 'pass', [], {}, 'before', 'after')]))
    assert 'unchanged — PASS' in html
    assert 'No findings.' in html
