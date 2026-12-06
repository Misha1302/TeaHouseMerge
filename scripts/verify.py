"""Run local checks on a clean revision and write a revision-bound, unsigned evidence receipt."""
from pathlib import Path
import subprocess, os, sys, json, hashlib, platform, datetime, importlib.metadata, urllib.request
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
 ('install',['npm','ci'],'install exact dependencies from the lockfile'),
 ('typecheck',['npm','run','typecheck'],'strict TS, no diagnostics'),
 ('fitness',['npm','run','lint'],'import boundaries pass'),
 ('content',['npm','run','check:content'],'valid fixture and rejects invalid definitions'),
 ('unit',['npm','run','test'],'all node tests pass'),
 ('mutation',[sys.executable,'scripts/mutation.py'],'deliberate energy mutation detected and copy removed'),
 ('build',['npm','run','build'],'tsc and static dist successful'),
 ('trace',['npm','run','report'],'requirements/tasks/observations link and graph valid')]:run(name,cmd,expected)
# Real HTTP smoke from the allowed Python client, not a browser interaction.
cmd = ['node', 'scripts/serve.mjs']
srv = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, env={**os.environ, 'PORT': '0'})
try:
    url = srv.stdout.readline().strip()
    if not url.startswith('http://127.0.0.1:'):
        raise RuntimeError(f'Unexpected server address: {url}')
    data = []
    for path, marker in [('/', 'Чайный сад'), ('/presentation/main.js', 'Session'), ('/style.css', 'board')]:
        with urllib.request.urlopen(url + path, timeout=5) as response:
            assert response.status == 200 and marker in response.read().decode()
        data.append(f'GET {path} 200 marker={marker}')
    record('http-smoke',['PORT=0',*cmd],0,'\n'.join(data).encode(),'HTTP 200 and matching content on this build')
finally:
    srv.terminate()
    srv.wait(timeout=5)
run('browser',['npm','run','test:e2e'],'4 viewport interactions, actual IndexedDB reload and CAS, touch/key, nine-order campaign, new guests and old-save migration, screenshots')
run('git-clean',['git','diff','--check'],'no whitespace errors; clean committed revision')
assert get('git','rev-parse','HEAD')==sha and not get('git','status','--porcelain')
status={r['id']:r['observed'] for r in checks};task_results={
 'T-A1':dict(status='VALIDATED' if all(status[k]=='PASS' for k in ['install','typecheck','fitness','content','build']) else 'PARTIAL',checks=['install','typecheck','fitness','content','build'],scope='locked compiler, build, fitness and fixture'),
 'T-A2':dict(status='VALIDATED' if status['unit']==status['mutation']=='PASS' else 'PARTIAL',checks=['unit','mutation'],scope='synthetic domain, not reference'),
 'T-A3':dict(status='VALIDATED' if status['unit']==status['browser']=='PASS' else 'PARTIAL',checks=['unit','browser'],scope='synthetic energy, order and HUD'),
 'T-A4':dict(status='VALIDATED' if status['unit']==status['browser']=='PASS' else 'PARTIAL',checks=['unit','browser'],scope='IndexedDB reload, race, migration and corruption scenarios'),
 'T-A5':dict(status='BLOCKED' if status['browser']=='BLOCKED' else 'PARTIAL',checks=['browser'],scope='automated interactions; visual inspection recorded separately'),
 'T-A6':dict(status='PARTIAL',checks=[],scope='separate renderer benchmark; physical device gate pending'),
 'T-A7':dict(status='PARTIAL',checks=['trace'],scope='linked docs; no installed reference'),
 'T-A8':dict(status='IMPLEMENTED',checks=['git-clean'],scope='external archive check recorded separately')}
for t in task_results.values():t['tested_revision']=sha
receipt=dict(revision=sha,branch=get('git','branch','--show-current'),timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),environment=dict(platform=platform.platform(),node=get('node','-v'),npm=get('npm','-v'),typescript=get('node_modules/.bin/tsc','-v'),python=sys.version,playwright=importlib.metadata.version('playwright'),chromium=os.environ.get('CHROMIUM_PATH','Playwright managed')),checks=checks,task_results=task_results,product_acceptance='NOT_RUN',external_release_gate='NOT_RUN',independent_reviewer='NOT_RUN',visual_inspection='SEPARATE_REVIEW',note='Unsigned local evidence, not release or user acceptance. Browser may be blocked by administrator. No bypass attempted.')
(out/'receipt.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+'\n');print('Receipt',out/'receipt.json',sha)
if any(x['observed']!='PASS' for x in checks):sys.exit(1)
