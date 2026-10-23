"""Generate an English 30-day archive without backdating source work."""
from source_archive import commit_info, source_exists, change_stats
from presentation import presenter
from html import escape
import ast
import json
import re
import subprocess
from collections import defaultdict
from datetime import date, timedelta
from common import ROOT, read

REMOTE = 'https://github.com/MicrosoftAinnavators/AI-Powered-Resource-Scaling-Advisor'
KINDS = {'retrospective': 'Retrospective source snapshot', 'post-internship': 'Independent post-internship work'}


def reporting_period():
    value = read('evidence/reporting-period.json')
    start, end = date.fromisoformat(value['start']), date.fromisoformat(value['end'])
    if end < start or (end - start).days + 1 != 30 or value['calendar_days'] != 30 or value['language'] != 'en':
        raise ValueError('The archive requires one inclusive 30-day English reporting window')
    return value


def period_dates(period):
    start = date.fromisoformat(period['start'])
    return [(start + timedelta(days=i)).isoformat() for i in range(period['calendar_days'])]


def validate_daily(data):
    if data.get('schema_version') != 1:
        raise ValueError('Unsupported daily report schema')
    period = reporting_period()
    agenda = read('evidence/review-agenda.json')['days']
    if [item['date'] for item in agenda] != period_dates(period):
        raise ValueError('Review agenda must cover the reporting period exactly once, in order')
    for item in agenda:
        for key in ('title', 'focus', 'sources', 'validation_agenda', 'intended_deliverable'):
            if not item.get(key):
                raise ValueError('Incomplete review agenda: ' + key)
        for source in item['sources']:
            if not (ROOT / source).is_file():
                raise ValueError('Missing review source: ' + source)
    seen = set()
    known_ids = {a['id'] for a in read('evidence/activity-manifest.yaml')['activities']}
    for report in data['reports']:
        day = date.fromisoformat(report['date'])
        if report['date'] != day.isoformat() or day in seen:
            raise ValueError('Duplicate or noncanonical date')
        seen.add(day)
        if report['kind'] not in KINDS or not report['owner'] or not report['evidence']:
            raise ValueError('Category, attribution and evidence required')
        for ref in report['evidence']:
            if ref not in known_ids and not (ROOT / ref).is_file():
                raise ValueError('Missing evidence reference: ' + ref)
        commit = report.get('commit')
        if commit is not None and not re.fullmatch(r'[0-9a-f]{40}', commit):
            raise ValueError('Commit must be a full hexadecimal revision')
        if report['kind'] == 'retrospective':
            if not commit:
                raise ValueError('Retrospective needs a source commit')
            actual = commit_info(commit)['author_date'][:10]
            if actual != report['date']:
                raise ValueError('Report date differs from source commit author date')
        for task in report['tasks']:
            for key in ('title', 'problem', 'work', 'impact', 'limitation', 'files'):
                if not task.get(key):
                    raise ValueError('Incomplete task field: ' + key)
            for source in task['files']:
                if not (ROOT / source).is_file():
                    raise ValueError('Missing task source: ' + source)
                if commit:
                    if not source_exists(commit,source):
                        raise ValueError('Task source missing from original snapshot: '+source)
        for key in ('summary', 'tests', 'metrics', 'decisions', 'next'):
            if not report.get(key):
                raise ValueError('Missing report field: ' + key)
    return True


def git_stats(commit):
    if not commit:
        return None
    return change_stats(commit)


def day_markdown(report, written_at):
    day = report['date']
    lines = [f"# {day} | {report['title']}", '', f"**Classification:** {KINDS[report['kind']]}  ",
             f"**Retrospective prepared:** {written_at}  ", f"**Attribution:** {report['owner']}", '',
             '> Supporting material outside the 29 June–28 July reporting window. A commit date establishes a repository event, not the dates on which every component was implemented.', '',
             '[Reporting calendar](../timeline.md) · [Contributor evidence](../contributors.md) · [Evidence audit](../audit.md)', '',
             '## Executive summary', '', report['summary'], '', '## Implementation and demonstrable effect', '']
    for i, task in enumerate(report['tasks'], 1):
        lines += [f"### {i}. {task['title']}", '', '**Engineering problem:** ' + task['problem'], '', '**Source-level implementation:** ' + task['work'], '',
                  '**Demonstrable effect:** ' + task['impact'], '', '**Limitations:** ' + task['limitation'], '', '**Relevant artifacts:**', '']
        for source in task['files']:
            lines.append(f'- [{source}]({REMOTE}/blob/{report["commit"]}/{source})' if report.get('commit') else f'- `{source}` — uncommitted local work recorded in the maintenance manifest.')
        lines.append('')
    lines += ['## Decisions and tradeoffs', ''] + ['- ' + item for item in report['decisions']]
    lines += ['', '## Validation', '', report['tests'], '', '## Impact and measurement boundaries', '', report['metrics'], '']
    stats = git_stats(report.get('commit'))
    if stats:
        lines += ['| Repository change | Count |', '| --- | --- |', f"| Files changed | {stats['files']} |", f"| Text lines added | {stats['added']} |", f"| Text lines removed | {stats['removed']} |", '',
                  'Diff volume is not working time, engineering quality, individual effort or performance improvement. Binary-file line counts are excluded.', '']
    elif day == '2026-10-21':
        verification = read('reports/generated/verification.json')
        lines += [f"**Recorded execution time (UTC):** {verification['verified_at']}", '', '| Local check | Recorded outcome |', '| --- | --- |']
        for result in verification['results']:
            count = result.get('tests_run', result.get('test_summary', {}).get('tests'))
            label = f"{result['status']} · {count} tests" if count is not None else result['status']
            lines.append(f"| {result['check']} | {label} |")
        lines += ['', 'This is a timestamped local execution record, not a current hosted CI result. Source: `reports/generated/verification.json`.', '']
    lines += ['## Evidence references', ''] + ['- `' + ref + '`' for ref in report['evidence']]
    if report.get('commit'):
        lines += ['', f"[Source commit and diff]({REMOTE}/commit/{report['commit']})"]
    lines += ['', '## Follow-up', ''] + ['- ' + item for item in report['next']]
    lines += ['', '## Individual and joint contributions', '', 'Git authorship, engineering ownership and shared outcomes are accounted for independently. Unknown responsibilities are not assigned to either contributor.', '']
    return '\n'.join(lines)


def contributor_drafts(item):
    """Render editable technical context without inventing individual ownership."""
    path = ROOT/'portfolio/daily-contributor-drafts.json'
    records = json.loads(path.read_text())['records']
    facts = read('portfolio/daily-technical-facts.json')['days']
    if [fact['date'] for fact in facts] != period_dates(reporting_period()):
        raise ValueError('Daily technical facts must cover the selected period exactly')
    fact = next(f for f in facts if f['date'] == item['date'])
    for field in ('technologies','implementation','concrete_output','technical_effect','inputs','outputs','tradeoff'):
        if not isinstance(fact.get(field),str) or not fact[field].strip():
            raise ValueError('Daily technical facts need concrete implementation and output descriptions')
    if fact['sources'] != item['sources']:
        raise ValueError('Daily facts must reference the selected source material')
    identity = presenter()
    people = [('alperen','Alperen Sümeroğlu'),('mustafa','Mustafa Şenoğlu')] if identity['key']=='joint' else [(identity['key'],identity['name'])]
    panels = []
    for key,name in people:
        record = next(r for r in records if r['date']==item['date'] and r['contributor']==key)
        if record['ownership_status'] != 'unverified' or any(not (ROOT/source).is_file() for source in record['sources']):
            raise ValueError('Contributor drafts require unverified ownership and existing source evidence')
        focus = record.get('editorial_focus')
        if focus not in ('implementation and data-flow analysis','validation and failure-boundary analysis'):
            raise ValueError('Unsupported editorial reading perspective')
        is_implementation = focus == 'implementation and data-flow analysis'
        if is_implementation:
            lens = 'Implementation and data-flow analysis'
            sections = [('Technology stack',fact['technologies']),('Implementation behavior',fact['implementation']),('Concrete project output',fact['concrete_output']),('Why this component matters',fact['technical_effect'])]
            contract_sections = [('Inputs',fact['inputs']),('Outputs',fact['outputs']),('Design tradeoff',fact['tradeoff'])]
            evidence_files = [source for source in item['sources'] if '/tests/' not in source and not source.startswith('tests/')]
            symbol_filter = lambda node: isinstance(node,(ast.FunctionDef,ast.ClassDef))
            evidence_label = 'Source interfaces to inspect'
        else:
            lens = 'Validation and failure-boundary analysis'
            sections = [('Technical context',fact['technologies']),('Verification question',item['focus']),('Validation approach',item['validation_agenda']),('Suggested validation artifact (not completed work)',item['intended_deliverable'])]
            contract_sections = [('Inputs under test',fact['inputs']),('Outputs to verify',fact['outputs']),('Design tradeoff and failure risk',fact['tradeoff'])]
            evidence_files = [source for source in item['sources'] if '/tests/' in source or source.startswith('tests/')]
            symbol_filter = lambda node: isinstance(node,ast.FunctionDef) and node.name.startswith('test_')
            evidence_label = 'Existing test definitions; execution is separately dated'
        evidence_entries = []
        for source in evidence_files:
            symbols = []
            if source.endswith('.py'):
                tree = ast.parse((ROOT/source).read_text())
                symbols = [node.name for node in (tree.body if is_implementation else ast.walk(tree)) if symbol_filter(node)][:6]
            evidence_entries.append('<li><code>'+escape(source)+'</code>'+(' — '+', '.join('<code>'+escape(symbol)+'</code>' for symbol in symbols) if symbols else '')+'</li>')
        evidence_html = '<ul>'+''.join(evidence_entries)+'</ul>' if evidence_entries else '<p>No test file is selected for this topic. The validation approach above is a proposed check, not an executed test result.</p>'
        fields = ''.join(f'<h4>{escape(label)}</h4><p>{escape(value)}</p>' for label,value in sections)
        contracts = ''.join(f'<div><h4>{escape(label)}</h4><p>{escape(value)}</p></div>' for label,value in contract_sections)
        panels.append(f'<section class="author-workspace" data-presenter="{key}" aria-label="{escape(name)} technical notes"><p class="draft-label">{escape(name).upper()} · RETROSPECTIVE TECHNICAL NOTES</p><h3>{escape(lens)}</h3><p class="shared-output-note">Alternating editorial reading perspective, not an attested responsibility assignment. Shared source artifacts do not establish individual work or dates.</p>{fields}<div class="contract-grid">{contracts}</div><h4>{escape(evidence_label)}</h4>{evidence_html}<details><summary>Personal attribution and measurement status</summary><p>PERSONAL ATTRIBUTION UNVERIFIED. {escape(record["personal_contribution"])}</p><p>{escape(record["measured_impact"])}</p></details></section>')
    if identity['key']=='joint':
        selector='<div class="contributor-switch"><label for="journal-contributor">Contributor view</label><select id="journal-contributor" aria-label="Select contributor"><option value="alperen">Alperen Sümeroğlu</option><option value="mustafa">Mustafa Şenoğlu</option></select><p>Select a person to read their drafting view. Shared context does not assign authorship.</p></div>'
        return '<div class="joint-author-reports">'+selector+''.join(panels)+'</div>'
    return panels[0]



def reporting_day_markdown(item, index, days, data):
    day = item['date']
    actual = next((r for r in data['reports'] if r['date'] == day), None)
    if actual:
        return day_markdown(actual, data['written_at'])
    catalog = read('portfolio/technical-work.json')['work']
    related = [w for w in catalog if set(w['sources']) & set(item['sources'])]

    nav = ['[← Calendar](../timeline.md)']
    if index: nav.append(f'[Previous day]({days[index-1]}.md)')
    if index+1 < len(days): nav.append(f'[Next day]({days[index+1]}.md)')
    lines = ['---', 'hide:', '  - toc', '---', f"# Day {index+1:02d} · {item['title']}", '',
        f"**{date.fromisoformat(day).strftime('%d %B %Y')}** · Technical source review · Prepared 22 October 2026", '',
        ' · '.join(nav), '',
        '> **Awaiting dated activity evidence.** This is a source walkthrough organized under a reporting date, not a claim that this work was performed on that day.', '',
        '## Engineering walkthrough', '', contributor_drafts(item), '',
        '## Technical focus', '', item['focus'], '',
        '## Technologies and implementation', '']
    for w in related:
        lines += [f"### {w['title']}", '', f"**{w['technologies']}**", '', w['implementation'], '',
            '**Engineering reasoning.** '+w['reasoning'], '', '**Technical output.** '+w['outcome'], '',
            f"[Explore this component](../index.md#{w['id']})", '']
    if any(w['id']=='dashboard' for w in related):
        lines += ['![SmartScale interface with synthetic demo data](../assets/dashboard-demo.jpg)', '', '*Local demonstration captured 22 October 2026; not a historical screenshot.*', '']
    lines += ['## Source walkthrough', '', 'Files selected for this topic:', '']
    for source in item['sources']:
        historical = source_exists('e38b8e4367f62ed832cd0e4424b69d890f46a9d2',source)
        link = f' — [view snapshot]({REMOTE}/blob/e38b8e4367f62ed832cd0e4424b69d890f46a9d2/{source})' if historical else ' — later supporting artifact'
        lines += [f'- `{source}`'+link]
        if source.endswith('.py'):
            tree = ast.parse((ROOT/source).read_text())
            symbols = [f'`{node.name}` (line {node.lineno})' for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
            if symbols: lines += ['', '  **Entry points:** '+', '.join(symbols[:10]), '']
            test_cases = [node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name.startswith('test_')]
            if test_cases:
                lines += ['  **Existing test definitions (execution is separately dated):**', '']
                lines += [f'  - `{node.name}` — line {node.lineno}' for node in test_cases[:8]]
                lines += ['']
    lines += ['', '## Validation agenda', '', item['validation_agenda'], '',
        '## Expected review artifact', '', item['intended_deliverable'], '',
        '## Impact and daily record', '',
        'No day-specific performance or cost improvement has been measured. The technical outputs above describe source behavior. Historical work performed, personal responsibility and test execution on this date remain unverified.', '',
        '<details><summary>Complete this daily record with original evidence</summary><p>Attach a dated note or commit, identify the contributor and work performed, and include original test output or raw measurements where available. Update evidence/daily-reports.json; later experiments retain their actual execution date.</p></details>', '',
        ' · '.join(nav), '']
    return '\n'.join(lines)


def generate():
    data = read('evidence/daily-reports.json')
    validate_daily(data)
    period = reporting_period()
    days = period_dates(period)
    agenda = read('evidence/review-agenda.json')['days']
    actual = {r['date']: r for r in data['reports']}
    for folder in ('docs/days', 'docs/weeks'):
        (ROOT/folder).mkdir(exist_ok=True)
    for i, item in enumerate(agenda):
        (ROOT/f"docs/days/{item['date']}.md").write_text(reporting_day_markdown(item, i, days, data))
    support = [r for r in data['reports'] if r['date'] not in days]
    for report in support:
        (ROOT/f"docs/days/{report['date']}.md").write_text(day_markdown(report, data['written_at']))
    # Preserve the earlier weekly URLs as English supporting-snapshot summaries.
    historical_weeks = defaultdict(list)
    for report in support:
        y, w, _ = date.fromisoformat(report['date']).isocalendar()
        historical_weeks[f'{y}-W{w:02d}'].append(report)
    for key, records in historical_weeks.items():
        text = f'# {key} | Supporting snapshot review\n\nThese records fall outside the selected reporting window. They do not establish activity within 29 June–28 July.\n\n'
        text += '\n'.join(f"- [{r['date']}: {r['title']}](../days/{r['date']}.md)" for r in records)
        (ROOT/f'docs/weeks/{key}.md').write_text(text+'\n')
    for start in range(0, len(agenda), 7):
        number = start//7+1
        group = agenda[start:start+7]
        lines = [f'# Week {number:02d} | {group[0]["date"]}–{group[-1]["date"]}', '',
                 '**Classification:** Reporting-period review. Source-review themes are editorial agenda items, not completed weekly objectives.', '',
                 '[Calendar](../timeline.md) · [Monthly review](../monthly-review.md)', '',
                 '## Daily report index', '', '| Day | Review focus | Activity evidence |', '| --- | --- | --- |']
        lines += [f"| [{r['date']}](../days/{r['date']}.md) | {r['title']} | {'Dated record available' if r['date'] in actual else 'Awaiting evidence'} |" for r in group]
        lines += ['', '## Engineering review agenda', '']
        for r in group:
            lines += [f"### {r['title']}", '', r['focus'], '', '**Intended review output:** '+r['intended_deliverable'], '']
        lines += ['## Completed work and decisions', '', 'No additional weekly accomplishments or design decisions are inferred from the review agenda. Completed work requires date-specific records and contributor attribution.', '',
                  '## Validation and impact', '', 'Historical test execution, performance improvement and shared outcomes remain unverified for this interval. Later executions retain their own measurement dates.', '',
                  '## Follow-up', '', 'Obtain the dated source notes, responsibility attestations and original validation outputs needed to turn this review index into an evidence-backed activity summary.', '']
        (ROOT/f'docs/weeks/week-{number:02d}.md').write_text('\n'.join(lines))
    payload = {'period':period, 'presenter':presenter(), 'reports':[]}
    fact_map = {fact['date']:fact for fact in read('portfolio/daily-technical-facts.json')['days']}
    for i,item in enumerate(agenda):
        r = actual.get(item['date'])
        payload['reports'].append({'date':item['date'],'day':i+1,'title':item['title'] if not r else r['title'],
            'kind':r['kind'] if r else 'evidence-pending','summary':r['summary'] if r else fact_map[item['date']]['implementation'],
            'owner':r['owner'] if r else 'No date-specific ownership established.',
            'metrics':r['metrics'] if r else 'No day-specific measured impact is supported.',
            'tasks':[{'title':t['title'],'impact':t['impact']} for t in r['tasks']] if r else [],
            'validation_agenda':item['validation_agenda'], 'intended_deliverable':item['intended_deliverable'],
            'technologies':fact_map[item['date']]['technologies'], 'concrete_output':fact_map[item['date']]['concrete_output'], 'technical_effect':fact_map[item['date']]['technical_effect']})
    (ROOT/'docs/assets/daily-reports.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    coverage=sum(day in actual for day in days)
    lines=['---', 'hide:', '  - toc', '---', '# Daily engineering journal', '', '**29 June–28 July 2026 · 30 calendar days · English technical archive**', '',
           f"**{presenter()['name']} · Technical archive**", '', 'Select a date to explore the implementation, technologies, concrete outputs and design choices. Each page connects the technical explanation to source files and existing test definitions.', '',
           f'> Evidence coverage: **{coverage} of 30 dates have supplied dated activity records.** Detailed source-review agendas are clearly separated from historical accomplishments. Supporting commits dated 22 June and 30 July remain outside this reporting window.', '',
           '<div id="engineering-calendar" data-calendar-source="../assets/daily-reports.json"><p>Loading the reporting calendar. If JavaScript is unavailable, use the daily index below.</p></div>', '',
           '[Technical work](index.md) · [Project report](project.md)', '',
           '## Daily report index', '', '| Day | Reporting date | Technical review focus | Status |','| --- | --- | --- | --- |']
    lines += [f"| {i+1:02d} | [{item['date']}](days/{item['date']}.md) | {item['title']} | {'Dated record available' if item['date'] in actual else 'Awaiting evidence'} |" for i,item in enumerate(agenda)]
    lines += ['', '## Weekly reviews', '']+[f'- [Week {i+1:02d}: {days[i*7]}–{days[min(i*7+6,29)]}](weeks/week-{i+1:02d}.md)' for i in range(5)]
    lines += ['', '## Supporting snapshots outside the reporting period', '']+[f"- [{r['date']}: {r['title']}](days/{r['date']}.md) — {KINDS[r['kind']]}" for r in support]
    lines += ['', '## Updating a daily record', '', 'Add genuinely dated activity to `evidence/daily-reports.json`, preserve its original date and ownership basis, and run `python scripts/generate_journals.py`. The calendar, navigation, daily pages and weekly reviews are rebuilt together. The editorial agenda lives separately in `evidence/review-agenda.json`; an agenda item must never be treated as proof of completed work.', '']
    (ROOT/'docs/timeline.md').write_text('\n'.join(lines))
    monthly=['# Monthly engineering evidence review', '', '**Reporting period:** 29 June–28 July 2026 (inclusive, 30 calendar days). This is the requested archive scope, not independent verification of either contributor’s employment dates.', '',
             '## Executive assessment', '', f'The archive provides 30 dated review pages, five weekly reviews and a component-specific technical agenda. Supplied contemporaneous activity coverage within the period is {coverage}/30 dates. The existing 22 June and 30 July snapshots support source analysis but do not fill the intervening daily history.', '',
             '## Engineering review structure', '', '| Interval | Review emphasis |','| --- | --- |',
             '| Week 01 · 29 June–5 July | Scope, configuration, telemetry, aggregation and decision policy |',
             '| Week 02 · 6–12 July | Schema, storage lifecycle, time boundaries, retention and scheduling |',
             '| Week 03 · 13–19 July | AI advisory contracts, failure handling, notifications and approval boundaries |',
             '| Week 04 · 20–26 July | Infrastructure safety, Flask/React provenance, trends and measurement methodology |',
             '| Closeout · 27–28 July | Contribution accounting, evidence coverage and publication readiness |', '',
             'These themes organize discussion of the supplied repository. They are not a reconstructed claim of what either contributor completed during those weeks.', '',
             '## Outcomes supported by evidence', '', 'Source snapshots establish repository artifacts. Current local tests and independent experiments have later timestamps and remain post-internship validation. No production performance, cost improvement, date-specific ownership or joint outcome is established for this window.', '',
             '## Contributor assessment', '', 'Alperen’s identity comes from local Git configuration; Mustafa’s name comes from historical Git authorship. Neither source independently verifies daily duties, team assignment or exact internship dates. Responsibility and account confirmation remain required before personal career claims are finalized.', '',
             '## Measurement standard', '', 'A quantitative result needs raw data, environment, hardware, repetitions, timestamp, units and limitations. A comparison additionally needs matched baseline/comparison conditions. Diff volume and test count are not substitutes for engineering impact.', '',
             '## Publication and next evidence', '', 'Maintain the rights/disclosure gate. Obtain non-sensitive activity attestations, dated notes, original execution records and task ownership. Update individual daily records rather than copying a persuasive narrative across missing dates.', '',
             '[Open the daily journal](timeline.md) · [Review the technical project](project.md) · [Inspect impact evidence](impact.md)', '']
    (ROOT/'docs/monthly-review.md').write_text('\n'.join(monthly))
    print(f'Generated 30 English reporting-day pages, 5 weekly reviews and {len(support)} supporting snapshot pages.')

if __name__ == '__main__':
    generate()
