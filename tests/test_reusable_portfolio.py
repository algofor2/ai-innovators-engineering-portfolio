import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from common import ROOT, read
from generate_portfolio import validate_profile, render_overview
from new_internship import create_archive

spec=importlib.util.spec_from_file_location('portable_archive',ROOT/'templates/internship/archive.py')
portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)


class ReusablePortfolioTests(unittest.TestCase):
    def test_profile_requires_real_case_study_paths(self):
        profile=read('portfolio/profile.json')
        self.assertTrue(validate_profile(profile))
        profile=copy.deepcopy(profile);profile['case_studies'][0]['page']='../../outside.md'
        with self.assertRaises(ValueError):validate_profile(profile)

    def test_overview_retains_attribution_and_draft_boundaries(self):
        text=render_overview(read('portfolio/profile.json'),read('evidence/reporting-period.json'))
        self.assertIn('not cleared for publication',text)
        self.assertIn('Task ownership',text)
        self.assertIn('No contemporaneous activity records',text)
        self.assertIn('case-studies/telemetry-policy.md',text)

    def test_new_archive_is_independent_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/'new'
            create_archive(dest,'fixture-archive','Independent test fixture','2027-01-01','2027-01-03',['Fixture Author'])
            profile=json.loads((dest/'profile.json').read_text())
            self.assertIsNone(profile['organization'])
            self.assertFalse(profile['affiliation_verified'])
            self.assertFalse(profile['publication_approved'])
            self.assertEqual(json.loads((dest/'activity-records.json').read_text())['records'],[])
            self.assertEqual(portable.render(dest),3)
            page=(dest/'site/index.html').read_text()
            self.assertNotIn('SmartScale',page)
            self.assertNotIn('Microsoft',page)
            self.assertIn('Evidence pending',page)
            with self.assertRaises(FileExistsError):create_archive(dest,'fixture-archive','No overwrite','2027-01-01','2027-01-03',['Fixture Author'])

    def test_dated_records_require_known_author_and_unchanged_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'note.txt').write_text('Non-sensitive fixture evidence')
            profile={'schema_version':1,'title':'Fixture','start':'2027-01-01','end':'2027-01-02','authors':['Fixture Author']}
            record={'date':'2027-01-01','contributor':'Fixture Author','classification':'reported activity','objective':'Review fixture','work':['Inspect fixture'],'validation':'Fixture check only','impact':'No measured production effect','evidence':[{'path':'note.txt','sha256':hashlib.sha256((root/'note.txt').read_bytes()).hexdigest()}]}
            self.assertTrue(portable.validate(profile,[record],root))
            duplicate=[record,copy.deepcopy(record)]
            with self.assertRaises(ValueError):portable.validate(profile,duplicate,root)
            changed=copy.deepcopy(record);changed['contributor']='Unknown Author'
            with self.assertRaises(ValueError):portable.validate(profile,[changed],root)
            changed=copy.deepcopy(record);changed['date']='2027-01-03'
            with self.assertRaises(ValueError):portable.validate(profile,[changed],root)
            (root/'note.txt').write_text('Changed evidence')
            with self.assertRaises(ValueError):portable.validate(profile,[record],root)

    def test_render_escapes_contributor_supplied_html(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            profile={'schema_version':1,'title':'<script>alert(1)</script>','start':'2027-01-01','end':'2027-01-01','authors':['Fixture Author']}
            record={'date':'2027-01-01','contributor':'Fixture Author','classification':'personal reflection','objective':'<img src=x onerror=alert(1)>','work':['Safe fixture'],'validation':'Not executed','impact':'Not measured','evidence':[]}
            (root/'profile.json').write_text(json.dumps(profile));(root/'activity-records.json').write_text(json.dumps({'records':[record]}))
            portable.render(root)
            text=(root/'site/days/2027-01-01.html').read_text()
            self.assertNotIn('<script>',text)
            self.assertNotIn('<img src=x',text)
            self.assertIn('&lt;img',text)

if __name__=='__main__':unittest.main()
