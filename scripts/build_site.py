"""Build a shared or individual portfolio while retaining shared provenance."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from common import ROOT
from validate_evidence import validate


def build(presenter_key='joint', site_dir=None):
    if presenter_key not in ('joint','alperen','mustafa'):
        raise ValueError('Unknown presentation identity')
    validate()
    env = dict(os.environ, PORTFOLIO_PRESENTER=presenter_key)
    for script in ('render_architecture.py','generate_certificates.py','generate_portfolio.py','generate_journals.py'):
        subprocess.run([sys.executable,'scripts/'+script],cwd=ROOT,env=env,check=True)
    name = {'joint':'Alperen & Mustafa','alperen':'Alperen Sümeroğlu','mustafa':'Mustafa Şenoğlu'}[presenter_key]
    config = (ROOT/'mkdocs.yml').read_text()
    config = config.replace('site_name: SmartScale | Engineering Portfolio','site_name: '+name+' | SmartScale')
    destination = Path(site_dir).resolve() if site_dir else ROOT/('site' if presenter_key=='joint' else 'site-'+presenter_key)
    with tempfile.NamedTemporaryFile('w',dir=ROOT,prefix='.presentation-',suffix='.yml') as temporary:
        temporary.write(config)
        temporary.flush()
        subprocess.run([sys.executable,'-m','mkdocs','build','--strict','--config-file',temporary.name,'--site-dir',str(destination)],cwd=ROOT,env=env,check=True)
    print('Built portfolio:',name,'at',destination)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--presenter',choices=('joint','alperen','mustafa'),default='joint')
    parser.add_argument('--site-dir')
    args=parser.parse_args()
    build(args.presenter,args.site_dir)
