"""Fail-closed structural, provenance and publication checks."""
from source_archive import commit_info, source_authors, source_bytes, source_record
import argparse
import hashlib
import math
import subprocess
from datetime import datetime
from common import ROOT, read, percentile
class EvidenceError(ValueError):
    """Validation failure; never disabled by Python optimization."""


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


CATEGORIES = {'verified internship activity', 'independently reconstructed public demonstration', 'reproducible post-internship experiment', 'personal technical reflection', 'pending verification'}

def validate_benchmark(data):
    require(data['schema_version'] == 1, 'Invalid evidence or benchmark')
    require(data['category'] == 'reproducible post-internship experiment', 'Invalid evidence or benchmark')
    require(data['verified'] is False and data['owner'] == 'unknown', 'Invalid evidence or benchmark')
    require(data['measured_at'] and data['git_revision'] and data['environment']['python'], 'Invalid evidence or benchmark')
    require(data['runner_sha256'] == hashlib.sha256((ROOT / 'scripts/run_benchmark.py').read_bytes()).hexdigest(), 'Invalid evidence or benchmark')
    cfg = data['config']
    require(cfg['samples'] > 0 and len(data['runs']) == cfg['repetitions'], 'Invalid evidence or benchmark')
    for run in data['runs']:
        values = run['timings_ns']
        require(len(values) == cfg['samples'] and all((isinstance(v, int) and v > 0 for v in values)), 'Invalid evidence or benchmark')
        require(sum(run['actions'].values()) == cfg['samples'], 'Invalid evidence or benchmark')
        for (key, q) in (('p50_ns', 0.5), ('p95_ns', 0.95), ('p99_ns', 0.99)):
            require(math.isclose(run[key], percentile(values, q)), 'Invalid evidence or benchmark')
        require(math.isclose(run['mean_ns'], sum(values) / len(values)), 'Invalid evidence or benchmark')
        require(math.isclose(run['rps'], len(values) / (sum(values) / 1000000000.0)), 'Invalid evidence or benchmark')

def validate_claim(claim):
    require(claim['scope'] and claim['unit'], 'Invalid evidence or benchmark')
    if claim['value'] is not None:
        require(claim['source'] and (ROOT / claim['source']).is_file(), 'Invalid evidence or benchmark')
        require(math.isfinite(claim['value']), 'Invalid evidence or benchmark')
    if claim['status'] == 'verified measurement':
        for key in ('raw_result', 'environment', 'hardware', 'repetitions', 'measured_at', 'limitations'):
            require(claim.get(key), f'Missing measured-claim field: {key}')
        require((ROOT / claim['raw_result']).is_file(), 'Invalid evidence or benchmark')
        if claim['unit'] == 'percent':
            from common import reduction
            require(math.isclose(claim['value'], reduction(claim['baseline'], claim['new'])), 'Invalid evidence or benchmark')

def validate(publication=False):
    from generate_journals import validate_daily
    validate_daily(read("evidence/daily-reports.json"))
    manifest = read('evidence/activity-manifest.yaml')
    require(manifest['schema_version'] == 1, 'Invalid evidence or benchmark')
    ids = set()
    for item in manifest['activities']:
        require(item['id'] not in ids, 'Invalid evidence or benchmark')
        ids.add(item['id'])
        datetime.fromisoformat(item['date'])
        commit_info(item['commit'])
        require(item['category'] in CATEGORIES, 'Invalid evidence or benchmark')
        require(item['owner'] in {'alperen', 'mustafa', 'both', 'unknown'}, 'Invalid evidence or benchmark')
        require(item['ownership_basis'] and item['date'] and (len(item['commit']) == 40), 'Invalid evidence or benchmark')
        for source in item['sources']:
            require((ROOT / source).is_file(), source)
        if item['category'] == 'verified internship activity':
            require(item.get('attestation') and item.get('disclosure_approved') is True, 'Invalid evidence or benchmark')
    contributions = read('evidence/contribution-manifest.yaml')
    require(set(contributions['contributors']) == {'alperen', 'mustafa'}, 'Invalid evidence or benchmark')
    snapshot = contributions['snapshot']
    authors = source_authors(snapshot)
    for person in contributions['contributors'].values():
        require(person['historical_commits'] == authors.count(person.get('historical_git_author_name', person['name'])), 'Historical commit count mismatch')
    inventory = read('evidence/source-inventory.json')
    for item in inventory['files']:
        original = source_bytes(inventory['snapshot'],item['path'])
        if original is None:
            record=source_record(inventory['snapshot'],item['path'])
            require(record['status']=='withheld' and record.get('reason') and record['sha256']==item['sha256'], 'Invalid withheld-source record')
        else:
            require(hashlib.sha256(original).hexdigest() == item['sha256'], 'Source inventory mismatch')
    result = ROOT / 'benchmarks/raw-results/policy.json'
    if result.exists():
        validate_benchmark(read('benchmarks/raw-results/policy.json'))
    for claim in read('evidence/claims.json')['claims']:
        validate_claim(claim)
    if publication:
        review = read('evidence/publication-review.yaml')
        for flag in ('approved', 'rights_confirmed', 'identities_confirmed', 'affiliations_confirmed', 'sanitized_history_confirmed'):
            require(review.get(flag) is True, f'Publication blocked: {flag}')
        require(review.get('reviewer') and review.get('reviewed_at') and (not review.get('blockers')), 'Invalid evidence or benchmark')
        require(contributions['contributors']['mustafa']['github'], 'Mustafa account missing')
        for report in (ROOT / 'reports').rglob('*.md'):
            rel = report.relative_to(ROOT).as_posix()
            approved = {x['path']: x['sha256'] for x in review['approved_files']}
            require(approved.get(rel) == hashlib.sha256(report.read_bytes()).hexdigest(), f'Unreviewed report: {rel}')
        for path in (ROOT / 'docs').rglob('*'):
            if path.is_file():
                rel = path.relative_to(ROOT).as_posix()
                approved = {x['path']: x['sha256'] for x in review['approved_files']}
                require(approved.get(rel) == hashlib.sha256(path.read_bytes()).hexdigest(), f'Unreviewed site file: {rel}')
    return True
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--publication', action='store_true')
    args = parser.parse_args()
    try:
        validate(args.publication)
    except (AssertionError, KeyError, ValueError) as exc:
        raise SystemExit(str(exc) or 'Invalid evidence or benchmark')
    print('Evidence and available benchmark validation passed.')
