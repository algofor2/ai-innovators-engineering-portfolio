from pathlib import Path
import sys, tempfile, random
import dotenv
# Never load the operational .env or database for a documentation screenshot.
dotenv.load_dotenv=lambda *a,**k: False
sys.path.insert(0,str(Path.cwd()/'smartscale'))
import config
import requests
requests.sessions.Session.request=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('External requests disabled in documentation renderer'))
config.DB_PATH=str(Path(tempfile.mkdtemp(prefix='smartscale-visual-'))/'demo.db')
config.DASHBOARD_DEMO_MODE=True
config.DASHBOARD_USERNAME='visual-demo'
config.DASHBOARD_PASSWORD='temporary-local-fixture'
config.CURRENT_PLAN_NAME='Synthetic demo plan'
from dashboard.app import app
from database import db_manager
random.seed(42)
db_manager.init_db()
import base64
with app.test_client() as client:
    response=client.get('/',headers={'Authorization':'Basic '+base64.b64encode(b'visual-demo:temporary-local-fixture').decode()})
    assert response.status_code==200
    html=response.get_data(as_text=True)
    html=html.replace('<body>','<body><div style="background:#164e63;color:white;text-align:center;padding:12px;font:600 14px sans-serif">PORTFOLIO PREVIEW · SYNTHETIC DEMO DATA · 22 OCTOBER 2026</div>')
    translations = {'prod-do-droplet-01 (Online)':'synthetic-demo-host', 'Sistem Ayarları':'Settings', 'Sistem Durumu & Uptime':'Observed uptime', '%99.98':'Not measured', 'Kesintisiz Aktif':'Demo interface', 'DigitalOcean NYC3':'No live deployment', 'AI Karar Başarısı':'Recommendation accuracy', '%98.4':'Not evaluated', '42/43 Aksiyon':'Synthetic example', 'Telegram Onaylı':'No approval recorded', 'Aylık Maliyet Tasarrufu':'Measured cost savings', '$142.00 / Ay':'Not measured', '%34 Optimizasyon':'No cost study', 'Otomatik Scale-Down':'Demo display', 'Aktif AI Modeli':'Provider integration', 'Groq Llama-3.3':'API adapters', '~1.2 sn Tepki':'No live model call', 'Anomali Filtresi Aktif':'Offline rendering', 'CPU Kullanımı (%) & Anomali Eşiği':'CPU usage · synthetic observations', 'Z-Score Eşiği: 2.5':'Illustrative series', 'RAM Kullanımı (%) & Bellek Trendi':'Memory usage · synthetic observations', 'Ort: %52.4':'Synthetic series', 'CPU Ortalaması (%)':'Average CPU (%)', 'CPU Maksimum (%)':'Maximum CPU (%)', 'RAM Ortalaması (%)':'Average RAM (%)', 'RAM Maksimum (%)':'Maximum RAM (%)'}
    for original, translated in translations.items(): html=html.replace(original,translated)
    target=Path('site/_preview');target.mkdir(parents=True,exist_ok=True)
    (target/'dashboard.html').write_text(html)
print('Rendered the source dashboard against an isolated synthetic database; external service requests disabled.')
