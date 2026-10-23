"""Sanitized exports must retain provenance without pretending withheld bytes are present."""
import hashlib
import json
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import source_archive


def fixture_archive(root):
    commit='a'*40
    raw=b'print("public test fixture")\n'
    file=root/commit/'files/sample.py';file.parent.mkdir(parents=True);file.write_bytes(raw)
    manifest={'schema_version':1,'commits':{commit:{'author_name':'Fixture Author','author_date':'2026-01-01T00:00:00+00:00','ancestor_authors':['Fixture Author'],'change_stats':{'files':2,'added':1,'removed':0},'files':{'sample.py':{'status':'available','sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)},'private.db':{'status':'withheld','sha256':'0'*64,'reason':'Operational data excluded'}}}}}
    (root/'manifest.json').write_text(json.dumps(manifest))
    return commit,file


def test_available_and_withheld_source_are_distinct(tmp_path,monkeypatch):
    commit,file=fixture_archive(tmp_path);monkeypatch.setattr(source_archive,'ARCHIVE',tmp_path)
    assert source_archive.source_bytes(commit,'sample.py')==file.read_bytes()
    assert source_archive.source_bytes(commit,'private.db') is None
    assert source_archive.source_record(commit,'private.db')['status']=='withheld'
    assert source_archive.source_authors(commit)==['Fixture Author']
    assert source_archive.change_stats(commit)['files']==2
    assert not source_archive.source_exists(commit,'missing.py')


def test_tampering_and_unsafe_revision_or_paths_fail(tmp_path,monkeypatch):
    commit,file=fixture_archive(tmp_path);monkeypatch.setattr(source_archive,'ARCHIVE',tmp_path)
    file.write_bytes(b'altered fixture')
    with pytest.raises(ValueError):source_archive.source_bytes(commit,'sample.py')
    with pytest.raises(ValueError):source_archive.source_record(commit,'../sample.py')
    with pytest.raises(ValueError):source_archive.commit_info('not-a-revision')
    with pytest.raises(ValueError):source_archive.commit_info('b'*40)
