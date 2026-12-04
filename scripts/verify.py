"""Run local checks on a clean revision and write a revision-bound, unsigned evidence receipt."""
from pathlib import Path
import subprocess, os, sys, json, hashlib, platform, datetime, importlib.metadata, urllib.request, time
root=Path.cwd(); out=Path(os.environ.get('EVIDENCE_DIR','evidence')).resolve();out.mkdir(parents=True,exist_ok=True)
def get(*cmd):return subprocess.check_output(cmd,text=True).strip()
sha=get('git','rev-parse','HEAD'); assert not get('git','status','--porcelain'), 'working tree must be clean'
checks=[]
def record(name,cmd,code,data,expected):
    p=out/(name+'.log');p.write_bytes(data);status='PASS' if code==0 else 'BLOCKED' if name=='browser' and b'ERR_BLOCKED_BY_ADMINISTRATOR' in data else 'FAIL'
    row=dict(id=name,command=cmd,cwd=str(root),revision=sha,expected=expected,observed=status,exit_code=code,log=p.name,sha256=hashlib.sha256(data).hexdigest());checks.append(row); print(name,status,code,flush=True)
def run(name,cmd,expected):
    p=subprocess.run(cmd,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);record(name,cmd,p.returncode,p.stdout,expected)
for name,cmd,expected in [
 ('install',['npm','ci','--offline'],'zero dependencies; lockfile accepted'),
 ('typecheck',['npm','run','typecheck'],'strict TS, no diagnostics'),
 ('fitness',['npm','run','lint'],'import boundaries pass'),
 ('content',['npm','run','check:content'],'valid fixture and rejects invalid definitions'),
 ('unit',['npm','run','test'],'all node tests pass'),
 ('mutation',[sys.executable,'scripts/mutation.py'],'deliberate energy mutation detected and copy removed'),
 ('build',['npm','run','build'],'tsc and static dist successful'),
 ('trace',['npm','run','report'],'requirements/tasks/observations link and graph valid')]:run(name,cmd,expected)
# Real HTTP smoke from the allowed Python client, not a browser interaction.
port=4174;cmd=['node','scripts/serve.mjs'];srv=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env={**os.environ,'PORT':str(port)})
try:
    data=[];ok=False
    for _ in range(50):
        try:
            for path,marker in [('/','Чайный сад'),('/presentation/main.js','Session'),('/style.css','board')]:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}{path}',timeout=.5) as r:
                    assert r.status==200 and marker in r.read().decode();data.append(f'GET {path} 200 marker={marker}')
            ok=True;break
        except OSError:time.sleep(.1)
    record('http-smoke',['PORT=4174',*cmd,'Python GET /, /presentation/main.js, /style.css'],0 if ok else 1,('\n'.join(data)+'\n').encode(),'HTTP 200 and expected content markers; not browser proof')
finally:srv.terminate();srv.wait(timeout=5)
run('browser',['npm','run','test:e2e'],'4 viewport interactions, actual IndexedDB reload and CAS, touch/key, screenshots')
run('git-clean',['git','diff','--check'],'no whitespace errors; clean committed revision')
assert get('git','rev-parse','HEAD')==sha and not get('git','status','--porcelain')
status={r['id']:r['observed'] for r in checks};task_results={
 'T-A1':dict(status='VALIDATED' if all(status[k]=='PASS' for k in ['install','typecheck','fitness','content','build']) else 'PARTIAL',checks=['install','typecheck','fitness','content','build'],scope='fallback compiler/fitness/content only'),
 'T-A2':dict(status='VALIDATED' if status['unit']==status['mutation']=='PASS' else 'PARTIAL',checks=['unit','mutation'],scope='synthetic domain, not reference'),
 'T-A3':dict(status='PARTIAL',checks=['unit','browser'],scope='domain tested; HUD not verified'),
 'T-A4':dict(status='PARTIAL',checks=['unit','browser'],scope='mock port + decode; real browser IDB not verified'),
 'T-A5':dict(status='BLOCKED' if status['browser']=='BLOCKED' else 'PARTIAL',checks=['browser'],scope='no inspected screenshots until human review'),
 'T-A6':dict(status='BLOCKED',checks=[],scope='npm registry DNS failure, renderer alternatives not executed'),
 'T-A7':dict(status='PARTIAL',checks=['trace'],scope='linked docs; no installed reference'),
 'T-A8':dict(status='IMPLEMENTED',checks=['git-clean'],scope='external archive check recorded separately')}
for t in task_results.values():t['tested_revision']=sha
receipt=dict(revision=sha,branch=get('git','branch','--show-current'),timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),environment=dict(platform=platform.platform(),node=get('node','-v'),npm=get('npm','-v'),typescript=get('tsc','-v'),python=sys.version,playwright=importlib.metadata.version('playwright'),chromium=os.environ.get('CHROMIUM_PATH','Playwright managed')),checks=checks,task_results=task_results,product_acceptance='NOT_RUN',external_release_gate='NOT_RUN',independent_reviewer='NOT_RUN',visual_inspection='NOT_RUN',note='Unsigned local evidence, not release or user acceptance. Browser may be blocked by administrator. No bypass attempted.')
(out/'receipt.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+'\n');print('Receipt',out/'receipt.json',sha)
if any(x['observed']=='FAIL' for x in checks):sys.exit(1)
