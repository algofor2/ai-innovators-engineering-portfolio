"""Read-only structural inventory of baseline Python and historical documents."""
import ast
import hashlib
import re
import subprocess
from common import ROOT, write

def inventory():
    baseline = 'e38b8e4367f62ed832cd0e4424b69d890f46a9d2'
    paths = subprocess.check_output(['git','ls-tree','-r','--name-only',baseline], cwd=ROOT,text=True).splitlines()
    components = []
    for path in paths:
        if not path.endswith(('.py','.jsx','.js','.html','.md','.toml','.txt')):
            continue
        source = subprocess.check_output(['git','show',baseline+':'+path],cwd=ROOT).decode('utf-8',errors='replace')
        entry = {'path':path,'lines':len(source.splitlines()),'sha256':hashlib.sha256(source.encode()).hexdigest(),'review':'source structure only; rights pending'}
        if path.endswith('.py'):
            tree=ast.parse(source)
            entry['functions']=[n.name for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
            entry['classes']=[n.name for n in ast.walk(tree) if isinstance(n,ast.ClassDef)]
            entry['test_functions']=sum(n.startswith('test_') for n in entry['functions'])
        # Record only indicator names, never matched values or arbitrary source excerpts.
        entry['indicators']=[label for label,pattern in [('synthetic data',r'mock|seed'),('external request',r'requests\.(post|get|put)|fetch\('),('credential configuration',r'API_KEY|BOT_TOKEN|PASSWORD'),('unsupported readiness or percentage claim',r'production.a haz|%100|100%')]
                             if re.search(pattern,source,re.I)]
        components.append(entry)
    historical=[]
    initial='3bd6e07525118083f0b5f864ba4c29cb3460dc3d'
    for name in ['GELISTIRICI_REHBERI.md','GELISTIRME_PLANI.md','PROJE_OZETI.md','YAPILACAKLAR.md','YAPILANLAR.md','agent_kodlama_prompti.md']:
        raw=subprocess.check_output(['git','show',initial+':'+name],cwd=ROOT)
        text=raw.decode('utf-8')
        historical.append({'path':name,'commit':initial,'sha256':hashlib.sha256(raw).hexdigest(),'lines':len(text.splitlines()),'test_count_claims':sorted(set(re.findall(r'\b(\d+) test',text))),'publication':'not republished; assertions unverified'})
    write('evidence/component-inventory.json',{'baseline':baseline,'components':components,'historical_documents':historical})
    print(f'Inventoried {len(components)} text/code files and {len(historical)} historical documents.')

if __name__ == '__main__': inventory()
