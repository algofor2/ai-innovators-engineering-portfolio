"""Portable internship archive renderer. Standard library only; local drafts by default."""
import hashlib
import html
import json
from datetime import date, timedelta
from pathlib import Path

STYLE = '''body{margin:0;background:#f4f7f9;color:#193944;font:16px/1.7 system-ui,sans-serif}main{max-width:1050px;margin:auto;padding:36px 22px}a{color:#14697a}header{background:linear-gradient(130deg,#123040,#195560);border-radius:16px;color:#eef8fa;padding:35px;margin:22px 0}header p{color:#ccdee4}header small{color:#aed8dd}h1{font-size:2.7rem;line-height:1.15;letter-spacing:-.04em}h2{margin-top:32px}small,.muted{color:#5b737e}.status{border-left:3px solid #c9903d;background:#fff9ed;padding:12px 18px;font-size:.87rem}.calendar{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px;margin:24px 0}.day{background:white;border:1px solid #ccdde4;border-radius:9px;padding:10px;text-decoration:none}.day strong,.day small{display:block}.recorded{border-color:#267f88;background:#e9f5f2}.panel{background:white;border:1px solid #d0dfe6;border-radius:12px;padding:25px;margin:20px 0}.nav{display:flex;gap:16px;flex-wrap:wrap}li{margin:8px 0}code{background:#e8f0f4;padding:2px 5px}footer{border-top:1px solid #cbdce3;margin-top:40px;padding-top:15px;font-size:.8rem}a:focus-visible{outline:3px solid #dc9c36;outline-offset:3px}@media(max-width:650px){.calendar{grid-template-columns:repeat(3,minmax(0,1fr))}h1{font-size:2rem}header{padding:24px}}'''


def read(root, path):
    return json.loads((root/path).read_text())


def dates(profile):
    start, end = date.fromisoformat(profile['start']), date.fromisoformat(profile['end'])
    count = (end-start).days+1
    if count < 1 or count > 366:
        raise ValueError('Reporting window must contain 1–366 calendar days')
    return [(start+timedelta(days=i)).isoformat() for i in range(count)]


def validate(profile, records, root):
    days = dates(profile)
    if profile.get('schema_version') != 1 or not profile.get('title') or not profile.get('authors'):
        raise ValueError('A title and explicitly named contributors are required')
    if any(not isinstance(name,str) or not name.strip() for name in profile['authors']):
        raise ValueError('Contributor names must be nonempty strings')
    seen = set()
    for record in records:
        day = record['date']
        if day not in days or day in seen:
            raise ValueError('Activity dates must be unique and within the selected window')
        seen.add(day)
        if record.get('contributor') not in profile['authors']:
            raise ValueError('An activity must name a configured contributor')
        if record.get('classification') not in {'reported activity', 'independent reconstruction', 'post-internship experiment', 'personal reflection'}:
            raise ValueError('Use an explicit, supported activity classification')
        for key in ('objective','work','validation','impact','evidence'):
            if key not in record:
                raise ValueError('Missing activity field: '+key)
        if not isinstance(record['work'], list) or not all(isinstance(item,str) for item in record['work']):
            raise ValueError('Work must be a list of textual activity statements')
        for key in ('objective','validation','impact'):
            if not isinstance(record[key],str):
                raise ValueError('Activity narrative fields must be text')
        for ref in record['evidence']:
            path = (root/ref['path']).resolve()
            if not path.is_relative_to(root.resolve()) or not path.is_file():
                raise ValueError('Evidence must reference a local file inside this archive')
            if hashlib.sha256(path.read_bytes()).hexdigest() != ref['sha256']:
                raise ValueError('Evidence hash mismatch')
        if record.get('quantitative_claims'):
            for claim in record['quantitative_claims']:
                for key in ('raw_result','sha256','unit','measured_at','environment','limitations'):
                    if not claim.get(key):
                        raise ValueError('Incomplete quantitative provenance: '+key)
                path=(root/claim['raw_result']).resolve()
                if not path.is_relative_to(root.resolve()) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=claim['sha256']:
                    raise ValueError('Quantitative raw result missing or changed')
    return True


def page(title, body, profile, home='index.html'):
    e=html.escape
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><style>{STYLE}</style></head><body><main><nav class="nav"><a href="{home}">Archive overview</a></nav><div class="status">Independent review draft. Contributor reports are not independently verified. Publication rights and affiliation require separate review.</div>{body}<footer>Prepared as an independently authored technical archive. Reporting dates do not independently verify employment or attendance. No employer endorsement is implied.</footer></main></body></html>'


def render(root):
    root=Path(root)
    profile=read(root,'profile.json');records=read(root,'activity-records.json')['records']
    validate(profile,records,root)
    e=html.escape;days=dates(profile);by_day={r['date']:r for r in records}
    out=root/'site';(out/'days').mkdir(parents=True,exist_ok=True)
    hero=f'<header><small>ENGINEERING INTERNSHIP ARCHIVE</small><h1>{e(profile["title"])}</h1><p>{e(profile["start"])} — {e(profile["end"])}</p><p>{e(" · ".join(profile["authors"]))}</p></header>'
    intro='<section class="panel"><h2>Problem, implementation, validation and impact</h2><p>This archive connects contributor-reported activity to source evidence. Dates without records remain explicitly unverified; no daily accomplishments are prefilled.</p></section>'
    calendar='<section aria-label="Dated reports"><h2>Daily engineering record</h2><div class="calendar">'
    offset=date.fromisoformat(days[0]).weekday()
    calendar+=''.join('<span aria-hidden="true"></span>' for _ in range(offset))
    for index,day in enumerate(days):
        record=by_day.get(day)
        calendar+=f'<a class="day {"recorded" if record else ""}" href="days/{day}.html"><small>DAY {index+1:02d}</small><strong>{e(day[8:])}</strong><small>{e(date.fromisoformat(day).strftime("%b %Y"))}</small><small>{"Contributor record" if record else "Evidence pending"}</small></a>'
        nav='<div class="nav">'
        if index:nav+=f'<a href="{days[index-1]}.html">Previous day</a>'
        if index+1<len(days):nav+=f'<a href="{days[index+1]}.html">Next day</a>'
        nav+='</div>'
        content=f'<header><small>DAY {index+1:02d} / {len(days)}</small><h1>{e(day)}</h1><p>{e(profile["title"])}</p></header>'+nav
        if record:
            content+=f'<section class="panel"><p class="muted">Contributor-reported · {e(record["classification"])}</p><h2>Engineering objective</h2><p>{e(record["objective"])}</p><h2>Work recorded</h2><ul>'+''.join(f'<li>{e(item)}</li>' for item in record['work'])+'</ul>'
            content+=f'<h2>Validation</h2><p>{e(record["validation"])}</p><h2>Impact and limitations</h2><p>{e(record["impact"])}</p><h2>Contributor</h2><p>{e(record["contributor"])}</p><h2>Evidence references</h2><ul>'+''.join(f'<li><code>{e(ref["path"])}</code> · SHA-256 <code>{e(ref["sha256"])}</code></li>' for ref in record['evidence'])+'</ul></section>'
        else:
            content+='<section class="panel"><h2>Awaiting a dated activity record</h2><p>No work, personal ownership or measured outcome has been assigned to this date.</p><h2>Record completion requirements</h2><ul><li>Actual objective, work performed and affected components.</li><li>Responsible contributor and the basis for attribution.</li><li>Original test or experiment output with its actual timestamp.</li><li>Observed effect, measurement conditions and limitations.</li><li>Non-sensitive evidence references and disclosure review.</li></ul></section>'
        (out/'days'/f'{day}.html').write_text(page(day,content,profile,home='../index.html'))
    calendar+='</div></section>'
    coverage=f'<section class="panel"><h2>Evidence coverage</h2><p>{len(records)} of {len(days)} reporting dates have contributor-reported activity. This is record coverage, not a measure of engineering productivity.</p><h2>Attribution and publication</h2><p>Organization, role, employment dates and publication rights require independent confirmation. Personal claims should reference specific activity records rather than the existence of the archive.</p></section>'
    (out/'index.html').write_text(page(profile['title'],hero+intro+calendar+coverage,profile))
    return len(days)


if __name__=='__main__':
    count=render(Path(__file__).resolve().parent)
    print(f'Built {count} dated review pages and an overview. No public deployment performed.')
