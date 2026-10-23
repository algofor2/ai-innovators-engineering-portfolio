"""Generate the reviewer-facing overview from a validated portfolio profile."""
from presentation import presenter
from html import escape
from pathlib import Path
from common import ROOT, read


def validate_profile(profile):
    if profile.get('schema_version') != 1:
        raise ValueError('Unsupported portfolio profile schema')
    for field in ('title', 'headline', 'summary', 'track', 'publication_status', 'author_status', 'organization_claim'):
        if not isinstance(profile.get(field), str) or not profile[field].strip():
            raise ValueError('Missing portfolio field: ' + field)
    if not profile.get('authors') or not all(isinstance(a, str) and a.strip() for a in profile['authors']):
        raise ValueError('Named contributors require explicit identity values')
    ids = set()
    for case in profile['case_studies']:
        if case['id'] in ids:
            raise ValueError('Duplicate case-study identifier')
        ids.add(case['id'])
        target = (ROOT/'docs'/case['page']).resolve()
        if not target.is_relative_to((ROOT/'docs').resolve()) or not target.is_file():
            raise ValueError('Case-study page must exist inside docs')
        if not case.get('source_paths'):
            raise ValueError('Case study needs source references')
        for source in case['source_paths']:
            if not (ROOT/source).is_file():
                raise ValueError('Missing case-study source: ' + source)
    return True


def render_overview(profile, period):
    validate_profile(profile)
    person = presenter()
    context = read('portfolio/internship-context.json')
    publication_review = read('evidence/publication-review.yaml')
    publication_note = (
        'Both contributors approved publication of this static portfolio on 23 October 2026. '
        'Program participation and certificate identities are contributor-confirmed; '
        'issuer authentication remains independently unverified.'
        if publication_review.get('approved')
        else 'This independently authored archive is not cleared for publication. '
        'Affiliation and disclosure details remain in the evidence review.'
    )
    work = read('portfolio/technical-work.json')['work']
    cards = '\n'.join(f'<a class="work-tile" href="# {w["id"]}"><small>{escape(w["technologies"])}</small><h3>{escape(w["title"])}</h3><p>{escape(w["problem"])}</p><span>Explore implementation ↓</span></a>'.replace('# ', '#') for w in work)
    sections = []
    for w in work:
        source = ', '.join('`'+p+'`' for p in w['sources'])
        sections.append(f"\n## {w['title']} {{: #{w['id']} }}\n\n**{w['technologies']}**\n\n{w['implementation']}\n\n**Engineering reasoning.** {w['reasoning']}\n\n**Technical output.** {w['outcome']}\n\n**Validation approach.** {w['validation']} Source tests: `{w['test_source']}`.\n\n<details><summary>Source files</summary><p>{escape(', '.join(w['sources']))}</p></details>\n")
    return f'''---
hide:
  - toc
---
# Technical work

<section class="work-hero"><p class="portfolio-eyebrow">{escape(person['name'].upper())} · ENGINEERING PORTFOLIO</p><p class="internship-context">{escape(context["organization"])} · {escape(context["program_name"])}</p><p class="context-status">Certificate images supplied · Independent portfolio</p><h2>SmartScale</h2><p class="portfolio-lead">From host telemetry to resource-scaling recommendations.</p><p>A technical walkthrough of the project: the technologies, implementation details, engineering choices and operator interface.</p><div class="portfolio-actions"><a class="primary" href="timeline/">Open the daily journal →</a><a href="project/">Read the project report</a><a href="certificates/">Certificates &amp; documents</a></div></section>

**Program:** {escape(context['program_name'])} · {escape(context['program_period'])}. Supplied certificates are dated **17 August 2026**. [View both completion certificates](certificates.md). The journal dates define a selected reporting window; the certificates do not specify individual start/end dates or a formal employment title.

## Technologies in the repository

<div class="technology-list"><span>Python</span><span>psutil</span><span>SQLite</span><span>Flask</span><span>React</span><span>Vite</span><span>Recharts</span><span>pandas / NumPy</span><span>HTTP model APIs</span><span>pytest</span><span>DigitalOcean adapter</span></div>

Python handles collection, policy and orchestration. SQLite keeps metric and event history. Flask exposes the backend interface; React and Recharts provide a separate dashboard implementation. pandas and NumPy support the trend-analysis module. Provider and notification adapters connect the service to external APIs.

## The project on screen

![SmartScale dashboard rendered from the original Flask template using synthetic metrics](assets/dashboard-demo.jpg)

*Original project interface, rendered locally on 22 October 2026 with synthetic metrics. Values and events illustrate the UI; they are not measured deployment results. [Screenshot provenance](screenshots.md).*

## Technical work, component by component

<div class="work-grid">{cards}</div>

{''.join(sections)}

## Daily reports and project narrative

The [daily journal](timeline.md) covers **29 June–28 July 2026**. Select a date to open its technical focus and source walkthrough. The [project report](project.md) connects the components into a complete system, including architecture, validation and limitations.

<details class="scope-note"><summary>Dates, authorship and publication status</summary><p>No contemporaneous activity records within the selected window were supplied. Calendar topics organize a later source review and do not establish daily accomplishments. Task ownership remains unverified at module level. Mustafa is named in historical Git authorship; the selected presenter is {escape(person['name'])}. Presentation identity does not establish sole authorship or individual module ownership. {publication_note}</p></details>

[Detailed policy analysis](case-studies/telemetry-policy.md) · [Contribution records](contributors.md) · [Evidence review](audit.md) · [Personal site editions](personal-editions.md) · [Reuse this format](reuse.md)
'''


def generate():
    profile=read('portfolio/profile.json')
    period=read(profile['period_source'])
    (ROOT/'docs/index.md').write_text(render_overview(profile,period))
    print('Generated the reviewer-facing portfolio overview.')

if __name__ == '__main__': generate()
