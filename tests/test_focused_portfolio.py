"""Guard the simplified reader journey and source-backed technical catalog."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from common import ROOT, read
from generate_portfolio import render_overview
from generate_journals import reporting_day_markdown, reporting_period, period_dates


def test_primary_navigation_exposes_work_journal_report_architecture_and_tests():
    import yaml
    nav=yaml.safe_load((ROOT/'mkdocs.yml').read_text().replace('!!python/name:pymdownx.superfences.fence_code_format',''))['nav']
    assert nav == [{'Technical work':'index.md'},{'Daily journal':'timeline.md'},{'Project report':'project.md'},{'System architecture':'architecture.md'},{'Tests & validation':'validation.md'},{'Certificates':'certificates.md'}]


def test_component_catalog_references_real_sources_and_tests():
    catalog=read('portfolio/technical-work.json')
    assert len(catalog['work'])==6
    assert 'unverified' in catalog['classification']
    for component in catalog['work']:
        for key in ('problem','implementation','reasoning','outcome','validation','technologies'):
            assert component[key].strip()
        assert all((ROOT/source).is_file() for source in component['sources'])
        assert (ROOT/component['test_source']).is_file()
    page=render_overview(read('portfolio/profile.json'),reporting_period())
    assert 'assets/dashboard-demo.jpg' in page
    assert 'synthetic metrics' in page
    for component in catalog['work']:
        assert '#'+component['id'] in page


def test_daily_walkthrough_contains_source_symbols_without_inventing_work():
    agenda=read('evidence/review-agenda.json')['days']
    days=period_dates(reporting_period())
    source_day=next((i,item) for i,item in enumerate(agenda) if 'smartscale/collector/noise_filter.py' in item['sources'])
    i,item=source_day
    page=reporting_day_markdown(item,i,days,read('evidence/daily-reports.json'))
    assert 'check_thresholds' in page
    assert 'get_action_required' in page
    assert 'not a claim that this work was performed' in page
    assert 'No day-specific performance' in page


def test_each_day_has_two_explicitly_unverified_contributor_drafts():
    records=read('portfolio/daily-contributor-drafts.json')['records']
    days=period_dates(reporting_period())
    assert len(records)==60
    assert {(r['date'],r['contributor']) for r in records}=={(day,author) for day in days for author in ('alperen','mustafa')}
    for record in records:
        assert record['ownership_status']=='unverified'
        assert 'Not yet attributed' in record['personal_contribution']
        assert 'Not measured' in record['measured_impact']
        assert all((ROOT/source).is_file() for source in record['sources'])
    from generate_journals import contributor_drafts
    page=contributor_drafts(read('evidence/review-agenda.json')['days'][0])
    assert 'Select contributor' in page
    assert 'data-presenter="alperen"' in page
    assert 'data-presenter="mustafa"' in page
    assert 'Shared context does not assign authorship' in page
    assert 'PERSONAL ATTRIBUTION UNVERIFIED' in page


def test_thirty_daily_reports_have_specific_technology_and_artifact_descriptions():
    facts=read('portfolio/daily-technical-facts.json')['days']
    assert [fact['date'] for fact in facts]==period_dates(reporting_period())
    assert len({fact['implementation'] for fact in facts})==30
    assert len({fact['concrete_output'] for fact in facts})==30
    for fact in facts:
        assert all(fact[key].strip() for key in ('technologies','implementation','concrete_output','technical_effect'))
        assert all((ROOT/source).is_file() for source in fact['sources'])
        assert 'not dated personal activity' in fact['classification']
    from generate_journals import contributor_drafts
    item=read('evidence/review-agenda.json')['days'][1]
    page=contributor_drafts(item)
    assert 'validate_config()' in page
    assert 'Concrete project output' in page
    assert 'python-dotenv' in page
    assert 'Expected review artifact' not in page


def test_single_presenter_export_changes_identity_without_assigning_ownership():
    from unittest.mock import patch
    from generate_journals import contributor_drafts
    from presentation import presenter
    item=read('evidence/review-agenda.json')['days'][2]
    with patch.dict('os.environ',{'PORTFOLIO_PRESENTER':'mustafa'}):
        page=contributor_drafts(item)
        assert 'data-presenter="mustafa"' in page
        assert 'Alperen' not in page
        assert 'PERSONAL ATTRIBUTION UNVERIFIED' in page
        assert 'psutil' in page
        assert 'Inputs under test' in page and 'Outputs to verify' in page and 'Design tradeoff' in page
        homepage=render_overview(read('portfolio/profile.json'),reporting_period())
        assert 'MUSTAFA ŞENOĞLU · ENGINEERING PORTFOLIO' in homepage
        assert 'does not establish sole authorship' in homepage
    with patch.dict('os.environ',{'PORTFOLIO_PRESENTER':'invented'}):
        import pytest
        with pytest.raises(ValueError): presenter()


def test_each_topic_has_specific_interface_and_tradeoff_details():
    facts=read('portfolio/daily-technical-facts.json')['days']
    assert len({fact['inputs'] for fact in facts})==30
    assert len({fact['outputs'] for fact in facts})==30
    for fact in facts:
        assert all(fact[field].strip() for field in ('inputs','outputs','tradeoff'))


def test_shared_view_keeps_individual_records_and_source_context_distinct():
    from unittest.mock import patch
    from generate_journals import contributor_drafts
    with patch.dict('os.environ',{'PORTFOLIO_PRESENTER':'joint'}):
        for item in read('evidence/review-agenda.json')['days']:
            page=contributor_drafts(item)
            assert page.count('data-presenter=')==2
            assert page.count('PERSONAL ATTRIBUTION UNVERIFIED')==2
            assert 'Select contributor' in page
        overview=render_overview(read('portfolio/profile.json'),reporting_period())
        assert 'ALPEREN &amp; MUSTAFA' in overview


def test_contributor_views_have_different_source_backed_content_without_invented_roles():
    from unittest.mock import patch
    from generate_journals import contributor_drafts
    item=read('evidence/review-agenda.json')['days'][2]
    with patch.dict('os.environ',{'PORTFOLIO_PRESENTER':'alperen'}):
        implementation=contributor_drafts(item)
    with patch.dict('os.environ',{'PORTFOLIO_PRESENTER':'mustafa'}):
        validation=contributor_drafts(item)
    assert 'Implementation behavior' in implementation
    assert 'Validation approach' not in implementation
    assert '_collect_single_sample' in implementation
    assert 'Verification question' in validation
    assert 'Implementation behavior' not in validation
    assert 'test_returns_dict_with_expected_keys' in validation
    for page in (implementation,validation):
        assert 'not an attested responsibility assignment' in page
        assert 'PERSONAL ATTRIBUTION UNVERIFIED' in page


def test_reading_lenses_alternate_for_both_people_without_assigning_historical_work():
    from unittest.mock import patch
    from generate_journals import contributor_drafts
    records=read('portfolio/daily-contributor-drafts.json')['records']
    days=period_dates(reporting_period())
    by_key={(record['date'],record['contributor']):record for record in records}
    agenda=read('evidence/review-agenda.json')['days']
    for i,day in enumerate(days):
        first=by_key[(day,'alperen')]
        second=by_key[(day,'mustafa')]
        assert first['editorial_focus']!=second['editorial_focus']
        assert (first['editorial_focus']=='implementation and data-flow analysis')==(i%2==0)
        for author,record in [('alperen',first),('mustafa',second)]:
            assert record['ownership_status']=='unverified'
            assert 'not a historical task' in record['perspective_status']
            with patch.dict('os.environ',{'PORTFOLIO_PRESENTER':author}):
                page=contributor_drafts(agenda[i])
                expected='Implementation behavior' if record['editorial_focus'].startswith('implementation') else 'Verification question'
                assert expected in page
                assert 'not an attested responsibility assignment' in page


def test_internship_role_is_visible_without_claiming_official_verification():
    context=read('portfolio/internship-context.json')
    assert context['official_title_verified'] is False
    assert context['affiliation_verified'] is False
    assert context['individual_dates_verified'] is False
    page=render_overview(read('portfolio/profile.json'),reporting_period())
    assert 'Microsoft Türkiye' in page
    assert 'AI Innovators Internship Program' in page
    assert '17 August 2026' in page
    assert 'Certificate images supplied' in page
    assert 'formal employment title' in page.lower()
