"""Validate local Markdown links in curated portfolio files without network access."""
import re
from urllib.parse import unquote
from common import ROOT

SCOPES = ['README.md', 'CONTRIBUTING.md', 'SECURITY.md', 'docs', 'contributors', 'joint-work', 'projects', 'research', 'reports', 'evidence', 'benchmarks']

def check():
    errors = []
    for scope in SCOPES:
        path = ROOT/scope
        files = path.rglob('*.md') if path.is_dir() else [path]
        for file in files:
            for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)', file.read_text()):
                target = target.split('#', 1)[0].strip('<>')
                if not target or re.match(r'^[a-z]+:', target):
                    continue
                dest = file.parent/unquote(target)
                if not dest.exists():
                    errors.append(f'{file.relative_to(ROOT)}: missing {target}')
    if errors:
        raise ValueError('\n'.join(errors))
    print('Curated local Markdown links passed.')

if __name__ == '__main__':
    check()
