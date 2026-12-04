"""Generate distinct role passwords locally, using a secret without printing it."""
import getpass,os,hashlib,hmac
from pathlib import Path
values={}
p=Path(__file__).resolve().parents[1]/'.env'
if p.exists():
    for line in p.read_text().splitlines():
        if '=' in line and not line.strip().startswith('#'):
            k,v=line.split('=',1);values[k.strip()]=v.strip().strip('"').strip("'")
key=os.getenv('APP_SIGNING_SECRET') or values.get('APP_SIGNING_SECRET') or os.getenv('GEMINI_API_KEY') or values.get('GEMINI_API_KEY')
if not key:key=getpass.getpass('Signing secret or Gemini API key (hidden): ').strip()
if not key:raise SystemExit('No secret provided.')
for role in ('ap','procurement','compliance','auditor'):
    override=os.getenv('DEMO_'+role.upper()+'_PASSWORD') or values.get('DEMO_'+role.upper()+'_PASSWORD')
    print(role+': '+(override or hmac.new(key.encode(),('procureiq-role-v1:'+role).encode(),hashlib.sha256).hexdigest()[:24]))
