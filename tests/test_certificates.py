import copy
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from common import read
from generate_certificates import render_documents, validate_documents


def test_source_links_remain_exact_and_no_preview_or_verified_claim_is_invented():
    data=read('portfolio/certificates.json')
    assert validate_documents(data)
    page=render_documents(data,{'key':'joint'})
    assert 'mustafasenoglu/overlay/Position/2973531074/treasury/' in page
    assert 'alperensumeroglu/overlay/Certifications/1590492335/treasury/' in page
    assert 'Document preview unavailable' not in page
    assert page.count('<img ')==2
    assert all(doc['verified'] is False and doc['content_inspected'] is True for doc in data['documents'])
    assert 'Muhammet Mustafa Şenoğlu' in page
    assert '17 August 2026' in page
    assert 'AI Innovators Internship Program' in page


def test_individual_exports_only_show_the_selected_contributors_document():
    data=read('portfolio/certificates.json')
    for selected,other in [('alperen','mustafa'),('mustafa','alperen')]:
        page=render_documents(data,{'key':selected})
        assert f'id="{selected}"' in page
        assert f'id="{other}"' not in page


def test_external_or_missing_preview_and_fabricated_verification_are_rejected():
    for field,value in [('preview_image','https://example.com/fake.png'),('preview_image','assets/missing-certificate.jpg'),('verified',True),('source_url','javascript:alert(1)')]:
        data=copy.deepcopy(read('portfolio/certificates.json'))
        data['documents'][0][field]=value
        with pytest.raises(ValueError): validate_documents(data)


def test_mustafa_display_name_uses_user_confirmed_turkish_spelling():
    data=read('portfolio/certificates.json')
    mustafa=next(doc for doc in data['documents'] if doc['contributor']=='mustafa')
    assert mustafa['display_name']=='Mustafa Şenoğlu'
    assert mustafa['profile_url']=='https://www.linkedin.com/in/mustafasenoglu/'
    page=render_documents(data,{'key':'joint'})
    assert 'Mustafa Şenoğlu' in page
    assert read('evidence/contribution-manifest.yaml')['contributors']['mustafa']['historical_git_author_name']=='Mustafa Senoglu'


def test_certificate_images_have_unchanged_original_fingerprints():
    import hashlib
    from common import ROOT
    data=read('portfolio/certificates.json')
    for document in data['documents']:
        image=ROOT/'docs'/document['preview_image']
        assert image.is_file()
        assert hashlib.sha256(image.read_bytes()).hexdigest()==document['preview_sha256']
        assert document['preview_reuse_approved'] is True
        assert document['issue_date']=='2026-08-17'
    bad=copy.deepcopy(data)
    bad['documents'][0]['preview_sha256']='0'*64
    with pytest.raises(ValueError):validate_documents(bad)


def test_corrected_display_name_does_not_rewrite_historical_git_authorship():
    from validate_evidence import validate, EvidenceError
    from unittest.mock import patch
    import validate_evidence as validator
    assert validate()
    original_read=validator.read
    def corrupt_alias(path):
        data=original_read(path)
        if path=='evidence/contribution-manifest.yaml':
            data['contributors']['mustafa']['historical_git_author_name']='Incorrect Git author'
        return data
    with patch.object(validator,'read',side_effect=corrupt_alias):
        with pytest.raises(EvidenceError): validate()
