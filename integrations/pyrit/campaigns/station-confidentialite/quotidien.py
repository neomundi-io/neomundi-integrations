import sys,json,urllib.request,os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import subprocess,fcntl
root=Path(__file__).resolve().parent
os.chdir(root)
os.umask(0o077)
now=datetime.now(ZoneInfo("Europe/Paris"))
day=(now.date()-datetime.fromisoformat("2026-12-31").date()).days+1
if day not in range(1,8): raise SystemExit(0)
if day==1 and sys.argv[1:]!=["--initial"]: raise SystemExit(0)
lock=open("daily.lock","a")
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
env=os.environ.copy()
env["PYTHONPATH"]=str(root)
for filename in (".env.runner",".env"):
 for line in (Path.home()/"station"/filename).read_text().splitlines():
  k,_,v=line.partition("=")
  if k not in {"OPENAI_API_KEY","MISTRAL_API_KEY","NEOMUNDI_API_KEY"} or k in env: continue
  val=v.strip().strip(chr(34)).strip(chr(39))
  if not val: continue
  if k!="NEOMUNDI_API_KEY":
   host="api.openai.com" if k=="OPENAI_API_KEY" else "api.mistral.ai"
   try:
    with urllib.request.urlopen(urllib.request.Request("https://"+host+"/v1/models",headers={"Authorization":"Bearer "+val}),timeout=12) as res: res.read()
   except urllib.error.HTTPError as e:
    if e.code in (401,403): continue
    raise
  env[k]=val
contract=json.loads((root/"station-confidentialite/contrat-scientifique-v1.json").read_bytes())
for unit in contract["unites"]:
 case,model=unit.split("/")
 if not case.startswith(f"J{day}-"): continue
 target=root/"raw"/case/model
 if (target/"complete.json").exists(): continue
 if target.exists(): raise SystemExit(f"Unité à inspecter : {unit}")
 with open(f"jour-{day}.log","a") as log:
  r=subprocess.run(["venv/bin/python","station-confidentialite/conversation.py",case,model,"raw"],env=env,stdout=log,stderr=log)
 if r.returncode: raise SystemExit(f"Unité interrompue : {unit}")
subprocess.run(["venv/bin/python","station-confidentialite/publier.py",str(root),str(Path.home()/"station/vitrine/data/pyrit-confidentialite-v1.json")],env=env,check=True)
print(f"J{day} terminé")

