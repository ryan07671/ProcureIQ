"""Calculate the reviewer access code without printing or uploading the Gemini key."""
import getpass,hashlib,hmac,os
from pathlib import Path
key=os.getenv('GEMINI_API_KEY','').strip()
path=Path(__file__).resolve().parents[1]/'.env'
if not key and path.exists():
    for line in path.read_text().splitlines():
        if line.strip().startswith('GEMINI_API_KEY='):key=line.split('=',1)[1].strip().strip('"').strip("'")
if not key:key=getpass.getpass('Gemini API key (hidden): ').strip()
if not key:raise SystemExit('No key provided.')
print('Reviewer access code:',hmac.new(key.encode(),b'procureiq-demo-access-v1',hashlib.sha256).hexdigest()[:20])
