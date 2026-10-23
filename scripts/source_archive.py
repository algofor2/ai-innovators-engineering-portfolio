"""Read original source evidence from Git or a sanitized, hash-checked export.

An export records original Git metadata; it does not recreate historical commits.
Withheld source bytes remain explicitly withheld and never pass as inspected content.
"""
import hashlib
import json
import re
import subprocess
from pathlib import PurePosixPath
from common import ROOT

ARCHIVE=ROOT/'evidence/source-archive'


def _git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,stderr=subprocess.DEVNULL)


def _entry(commit):
    if not re.fullmatch('[0-9a-f]{40}',commit):
        raise ValueError('Invalid original source revision')
    manifest=json.loads((ARCHIVE/'manifest.json').read_text())
    if manifest.get('schema_version')!=1 or commit not in manifest['commits']:
        raise ValueError('Unknown archived source revision')
    return manifest['commits'][commit]


def commit_info(commit):
    if (ARCHIVE/'manifest.json').is_file():
        return _entry(commit)
    values=_git('show','-s','--format=%an%n%aI',commit).decode().splitlines()
    return {'author_name':values[0],'author_date':values[1]}


def source_record(commit,path):
    if PurePosixPath(path).is_absolute() or '..' in PurePosixPath(path).parts:
        raise ValueError('Unsafe source path')
    if (ARCHIVE/'manifest.json').is_file():
        entry=_entry(commit)['files'].get(path)
        if not entry: raise ValueError('Source not present in archived revision: '+path)
        return entry
    raw=_git('show',commit+':'+path)
    return {'sha256':hashlib.sha256(raw).hexdigest(),'status':'available','bytes':len(raw)}


def source_bytes(commit,path):
    record=source_record(commit,path)
    if record['status']=='withheld':
        return None
    if record['status']!='available': raise ValueError('Invalid source availability status')
    raw=(ARCHIVE/commit/'files'/path).read_bytes() if (ARCHIVE/'manifest.json').is_file() else _git('show',commit+':'+path)
    if hashlib.sha256(raw).hexdigest()!=record['sha256']:
        raise ValueError('Archived source fingerprint mismatch: '+path)
    return raw


def source_exists(commit,path):
    try: source_record(commit,path); return True
    except (ValueError,subprocess.CalledProcessError): return False


def source_authors(commit):
    if (ARCHIVE/'manifest.json').is_file(): return _entry(commit)['ancestor_authors']
    return _git('log',commit,'--format=%an').decode().splitlines()


def change_stats(commit):
    if (ARCHIVE/'manifest.json').is_file(): return _entry(commit)['change_stats']
    rows=_git('diff-tree','--root','--no-commit-id','--numstat','-r',commit).decode().splitlines()
    return {'files':len(rows),'added':sum(int(row.split('\t')[0]) for row in rows if row.split('\t')[0].isdigit()),'removed':sum(int(row.split('\t')[1]) for row in rows if row.split('\t')[1].isdigit())}
