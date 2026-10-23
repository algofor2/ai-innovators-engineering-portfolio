"""Create an independent portable archive without copying current internship claims."""
import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path
from common import ROOT


def create_archive(destination, slug, title, start, end, authors):
    from datetime import date
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',slug):
        raise ValueError('Use a lowercase hyphenated identifier')
    count=(date.fromisoformat(end)-date.fromisoformat(start)).days+1
    if not 1<=count<=366 or not title.strip() or not authors or any(not a.strip() for a in authors):
        raise ValueError('Provide a valid 1–366-day window, title and explicitly named contributors')
    destination=Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('Destination already exists; nothing was overwritten')
    destination.parent.mkdir(parents=True,exist_ok=True)
    temporary=Path(tempfile.mkdtemp(prefix='.archive-',dir=destination.parent))
    try:
        profile={'schema_version':1,'id':slug,'title':title,'start':start,'end':end,'authors':authors,
                 'organization':None,'role':None,'affiliation_verified':False,'publication_approved':False,
                 'classification':'Independently authored review draft'}
        (temporary/'profile.json').write_text(json.dumps(profile,indent=2)+'\n')
        (temporary/'activity-records.json').write_text(json.dumps({'schema_version':1,'records':[]},indent=2)+'\n')
        shutil.copyfile(ROOT/'templates/internship/archive.py',temporary/'archive.py')
        (temporary/'.gitignore').write_text('site/\n__pycache__/\n.env\n*.log\n*.db*\n')
        (temporary/'README.md').write_text(f'''# {title}

Independent technical archive · {start}–{end} · {count} calendar days.

## Build the local review site

```sh
python archive.py
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

Open the localhost address. The builder uses the Python standard library. No source code, company association, personal achievement or activity from another internship has been copied into this archive.

## Record real activity

Add dated records to `activity-records.json`. Required fields: `date`, `contributor` (one configured author), `classification`, `objective`, `work` (a list), `validation`, `impact` and `evidence` (a list of local `path` / `sha256` objects). Supported classifications: reported activity, independent reconstruction, post-internship experiment and personal reflection.

An evidence reference must resolve inside this archive and match its SHA-256. `quantitative_claims`, when present, require a raw result path/hash, unit, measured_at, environment and limitations. Structural checks do not independently verify narrative truth.

## Publication and contribution

All rendered entries remain explicitly contributor-reported. Keep private records, credentials and restricted employer material outside the public source tree. Verify each author's role and dates separately. Do not infer engineering ownership from a name or manufacture Git history. Obtain rights/disclosure clearance before enabling public hosting; the included workflow builds only and has no deployment step.

## Reusable structure

`profile.json` controls title, period and contributors. `activity-records.json` stores dated evidence. `archive.py` validates the record boundaries and renders an accessible overview plus individual day pages. Start with actual records; blank dates remain evidence-pending.
''')
        workflow=temporary/'.github/workflows';workflow.mkdir(parents=True)
        (workflow/'archive.yml').write_text('''name: Build review archive
on: [push, pull_request]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: python archive.py
''')
        temporary.rename(destination)
    except Exception:
        shutil.rmtree(temporary)
        raise
    return destination


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ('output','slug','title','start','end'):p.add_argument('--'+flag,required=True)
    p.add_argument('--author',action='append',required=True)
    a=p.parse_args()
    dest=create_archive(a.output,a.slug,a.title,a.start,a.end,a.author)
    print(f'Created a separate review archive at {dest}; no existing portfolio claims or records copied.')
