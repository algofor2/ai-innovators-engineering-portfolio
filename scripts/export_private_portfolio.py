"""Create a clean private-upload tree without copying original Git history or operational data."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from datetime import datetime,timezone
from common import ROOT
from source_archive import commit_info, change_stats

DIRECTORIES=('.github','contributors','docs','evidence','joint-work','projects','research','benchmarks','reports','portfolio','scripts','templates','tests','smartscale')
FILES=('.gitignore','.markdownlint-cli2.jsonc','README.md','CONTRIBUTING.md','SECURITY.md','LICENSE','CITATION.cff','pyproject.toml','mkdocs.yml','requirements-portfolio.txt')
SKIP_DIRS={'.git','node_modules','__pycache__','.pytest_cache','.mypy_cache','.ruff_cache','.venv','venv','dist','build','source-archive'}
HISTORICAL_NOTES={'GELISTIRICI_REHBERI.md','GELISTIRME_PLANI.md','PROJE_OZETI.md','YAPILACAKLAR.md','YAPILANLAR.md','agent_kodlama_prompti.md'}


def excluded(path):
    parts=Path(path).parts
    name=Path(path).name.lower()
    return (bool(set(parts)&SKIP_DIRS) or name=='.ds_store' or name=='contact.html'
            or (name.startswith('.env') and name!='.env.example')
            or any(name.endswith(suffix) for suffix in ('.db','.db-wal','.db-shm','.sqlite','.sqlite3','.log','.pem','.key','.p12','.pfx','.pyc'))
            or (path.startswith('reports/generated/') and name.endswith('.pdf')))


def export(destination):
    destination=Path(destination).resolve()
    if destination.exists(): raise FileExistsError('Export refuses to overwrite an existing tree')
    destination.mkdir(parents=True)
    copied=[]; withheld=[]
    for relative in FILES:
        shutil.copy2(ROOT/relative,destination/relative);copied.append(relative)
    for folder in DIRECTORIES:
        for source in sorted((ROOT/folder).rglob('*')):
            if not source.is_file(): continue
            relative=source.relative_to(ROOT).as_posix()
            if excluded(relative):
                withheld.append(relative);continue
            target=destination/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target);copied.append(relative)
    archive=destination/'evidence/source-archive'
    archive.mkdir(parents=True)
    commits={}
    for revision in ('3bd6e07525118083f0b5f864ba4c29cb3460dc3d','e38b8e4367f62ed832cd0e4424b69d890f46a9d2'):
        metadata=commit_info(revision)
        metadata['change_stats']=change_stats(revision)
        metadata['ancestor_authors']=subprocess.check_output(['git','log',revision,'--format=%an'],cwd=ROOT,text=True).splitlines()
        metadata['files']={}
        paths=subprocess.check_output(['git','ls-tree','-r','--name-only',revision],cwd=ROOT,text=True).splitlines()
        for relative in paths:
            raw=subprocess.check_output(['git','show',revision+':'+relative],cwd=ROOT)
            record={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
            if excluded(relative) or relative in HISTORICAL_NOTES:
                record.update(status='withheld',reason='Operational data, private/contact material or historical notes excluded from upload; metadata only.')
            else:
                record['status']='available'
                target=archive/revision/'files'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            metadata['files'][relative]=record
        commits[revision]=metadata
    manifest={'schema_version':1,'exported_at':datetime.now(timezone.utc).isoformat(),'source_repository':'https://github.com/MicrosoftAinnavators/AI-Powered-Resource-Scaling-Advisor','classification':'Sanitized source snapshot archive; original Git objects and history are not included','commits':commits}
    (archive/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
    record={'created_at':manifest['exported_at'],'target_repository':'https://github.com/algofor2/ai-innovators-engineering-portfolio','intended_visibility':'private','original_history_included':False,'copied_files':len(copied),'excluded_current_paths':withheld,'not_copied':['Original .git directory and history','landing-page directory','Build/dependency caches','Generated draft PDFs'],'publication_approved':False}
    (destination/'evidence/private-export.json').write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n')
    (destination/'PRIVATE_UPLOAD.md').write_text('''# Private portfolio upload

This is a clean export of the independently authored SmartScale technical portfolio. The original working repository and its Git history remain unchanged. This repository starts with its own present-day commit; it does not simulate historical internship commits.

Operational databases, WAL/SHM files, logs, real environment files, private keys, contact-page content, dependency folders and build outputs are excluded. Selected original source snapshots and their Git metadata are retained in `evidence/source-archive/`, with SHA-256 checks and explicit metadata-only records for withheld files. The archive is not the original Git history and does not provide independent proof of historical authorship.

Keep this repository private while rights, disclosure and personal attribution review remain incomplete. The Pages publication workflow is manually triggered and blocked by the unapproved publication registry. Uploading this tree is not approval to publish it publicly.

```sh
python -m pip install -r requirements-portfolio.txt
python -m pytest tests -q
python scripts/build_site.py
```

The resulting `site/` directory is a local preview build. Original source references continue to point to their original repository and revisions. Source bytes marked withheld are not available in this export; their hashes must not be interpreted as a content review.
''')
    return record


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True);args=parser.parse_args()
    result=export(args.output);print('Prepared',result['copied_files'],'current files; operational data and original Git history excluded.')
