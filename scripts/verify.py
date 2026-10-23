"""Run the local portfolio pipeline and record actual outcomes without publishing."""
import importlib.metadata
import json
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from common import ROOT, write


def main():
    results = []
    steps = [
        ('Evidence/provenance', ['scripts/validate_evidence.py'], ROOT),
        ('Offline synthetic experiment', ['scripts/run_benchmark.py'], ROOT),
        ('Metrics/dashboard', ['scripts/generate_metrics.py'], ROOT),
        ('Daily and weekly reports', ['scripts/generate_journals.py'], ROOT),
        ('Portfolio unit tests', ['-m', 'unittest', 'discover', '-s', 'tests', '-v'], ROOT),
    ]
    with tempfile.TemporaryDirectory() as temp:
        xml = str(__import__('pathlib').Path(temp)/'application.xml')
        steps += [
            ('Application tests', ['-m', 'pytest', 'tests', '-q', '--junitxml='+xml], ROOT/'smartscale'),
            ('Draft report generation', ['scripts/generate_reports.py'], ROOT),
            ('Curated local links', ['scripts/check_links.py'], ROOT),
            ('Strict MkDocs build', ['scripts/build_site.py'], ROOT),
        ]
        for name, args, cwd in steps:
            start = time.perf_counter()
            process = subprocess.run([sys.executable, *args], cwd=cwd, text=True, capture_output=True)
            record = {'check': name, 'exit_code': process.returncode,
                      'duration_seconds': round(time.perf_counter()-start, 3),
                      'status': 'passed' if process.returncode == 0 else 'failed'}
            if name == 'Portfolio unit tests':
                match = re.search(r'Ran (\d+) tests?', process.stderr)
                record['tests_run'] = int(match.group(1)) if match else None
            if name == 'Application tests' and __import__('pathlib').Path(xml).exists():
                suite = ET.parse(xml).getroot().find('testsuite')
                record['test_summary'] = {key: int(suite.attrib[key]) for key in ['tests','failures','errors','skipped']}
            results.append(record)
            print(f"{name}: {record['status']}", flush=True)
        gate = subprocess.run([sys.executable, 'scripts/validate_evidence.py', '--publication'], cwd=ROOT, capture_output=True, text=True)
        gate_status = 'blocked as expected' if gate.returncode else 'approved by current registry'
        versions = {name: importlib.metadata.version(name) for name in ['mkdocs','mkdocs-material','reportlab','pypdf','pytest','flask','psutil','pandas','requests']}
        data = {'verified_at': datetime.now(timezone.utc).isoformat(), 'python': sys.version.split()[0],
                'results': results, 'publication': gate_status, 'versions': versions,
                'not_executed_locally': ['Hosted GitHub Actions', 'Full-history Gitleaks scan', 'External HTTP link checks', 'GitHub branch protection configuration']}
        write('reports/generated/verification.json', data)
        portfolio_total = next(r['tests_run'] for r in results if r['check'] == 'Portfolio unit tests')
        application = next(r.get('test_summary', {}) for r in results if r['check'] == 'Application tests')
        application_total = application.get('tests', 'unknown')
        lines = ['# Local verification record', '', f"Executed {data['verified_at']} using Python {data['python']}.", '', '| Check | Outcome |', '| --- | --- |']
        lines += [f"| {r['check']} | {r['status']} |" for r in results]
        lines += ['', f'Portfolio: {portfolio_total} tests. Application: {application_total} tests. These are current local execution counts, not internship test results. The reconstruction-equivalence and opt-in demo tests are post-internship additions.', '', f'Publication: **{gate_status}**. No final report or site was published.', '', 'Not executed locally: hosted Actions, full-history Gitleaks, external HTTP link checks and remote protection settings. Current test passes do not establish production reliability.', '', 'Initial application check: 13 failures / 147 passes including the new equivalence test. Post-internship maintenance corrected translation-stale assertions, opt-in demo data and rate-limit diagnostics. See the audit for historical claims.']
        (ROOT/'reports/generated/verification.md').write_text('\n'.join(lines)+'\n')
    return int(any(r['exit_code'] != 0 for r in results))


if __name__ == '__main__':
    raise SystemExit(main())
