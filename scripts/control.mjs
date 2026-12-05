/** Local-only development control; no build, mutation, deployment or readiness calculation. */
import http from 'node:http';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {readFileSync, readdirSync, realpathSync, existsSync, statSync} from 'node:fs';
import {dirname, extname, join, relative, resolve, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const read = path => readFileSync(join(root, path), 'utf8');
const git = (...args) => execFileSync('git', args, {cwd:root, encoding:'utf8'}).trim();
const escape = value => String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const digest = path => createHash('sha256').update(readFileSync(path)).digest('hex');
const allowedImageTypes = {'.png':'image/png','.webp':'image/webp','.jpg':'image/jpeg','.jpeg':'image/jpeg'};
function filesUnder(path, allowed) {
  if (!existsSync(join(root,path))) return [];
  const result=[];
  for(const entry of readdirSync(join(root,path),{withFileTypes:true})) {
    const next=join(path,entry.name);
    if(entry.isDirectory()) result.push(...filesUnder(next,allowed));
    else if(entry.isFile() && allowed(next)) result.push(next);
  }
  return result.sort();
}
function snapshot() {
  const revision=git('rev-parse','HEAD'), changes=git('status','--porcelain');
  const r=JSON.parse(read('docs/requirements.json'));
  const receiptPath='evidence/receipt.json';
  let receipt=null, receiptStatus='NOT_RUN', receiptNote='Нет локальной квитанции';
  try {
    receipt=JSON.parse(read(receiptPath));
    if(!Array.isArray(receipt.checks)||!receipt.checks.length) throw Error('нет проверок');
    const valid=receipt.checks.every(c=> /^[a-z-]+\.log$/.test(c.log) && c.revision===receipt.revision && digest(join(root,'evidence',c.log))===c.sha256);
    if(!valid) throw Error('несовпадение хеша/ревизии журнала');
    if(receipt.revision!==revision) {receiptStatus='STALE';receiptNote='Квитанция относится к другой ревизии';}
    else if(changes) {receiptStatus='BASELINE_ONLY';receiptNote='HEAD совпадает, но рабочее дерево изменено — квитанция не относится к текущему коду';}
    else {receiptStatus='HEAD_MATCH';receiptNote='Совпадают HEAD и хеши журналов; это не продуктовая приёмка';}
  } catch(e) {if(existsSync(join(root,receiptPath))) {receiptStatus='UNVERIFIED';receiptNote=String(e.message);}}
  const auditPaths=filesUnder('docs/visual-audit',p=>p.endsWith('.md'));
  const audits=auditPaths.map(path=>{
    const source=read(path);
    const findings=source.split('\n').flatMap(line=>{
      const m=line.match(/^\|\s*(High|Medium|Low|Critical)\s*\|([^|]+)\|([^|]+)\|\s*$/i);
      return m?[{severity:m[1],observation:m[2].trim(),criterion:m[3].trim()}]:[];
    });
    return {path,findings,source};
  });
  const images=[
    ...filesUnder('docs/visual-audit', p=>Object.hasOwn(allowedImageTypes,extname(p))),
    ...filesUnder('evidence', p=>Object.hasOwn(allowedImageTypes,extname(p)))
  ].map(path=>({path,group:path.startsWith('docs/visual-audit/')?'Архив визуального аудита':'Локальные свидетельства (разные прогоны)',mtime:statSync(join(root,path)).mtime.toISOString()}));
  const defects=JSON.parse(read("docs/visual-audit/defects.json"));
  const tracks=JSON.parse(read("docs/workstreams.json")).tracks;
  return {revision,changes,r,defects,tracks,receipt,receiptStatus,receiptNote,audits,images};
}

function render(d) {
  const {r,revision,changes,receipt,receiptStatus,receiptNote,audits,images}=d;
  const e=escape;
  const statusCounts={};
  for(const t of r.tasks) statusCounts[t.status]=(statusCounts[t.status]??0)+1;
  const taskRow=t=>`<tr><td><b>${e(t.id)}</b><small>${e(t.priority)} · ${e(t.owner)}</small></td><td>${e(t.deliverable)}<small>${e(t.requirements.join(', '))}</small></td><td><span class="badge">${e(t.status)}</span></td><td>${e(t.acceptance)}<small>Проверка: ${e(t.verification)}</small></td><td>${e(t.blocker)}<small>Зависимости: ${e(t.dependencies.join(', ')||'нет')}<br>Revision: ${e(t.tested_revision)}<br>Evidence: ${e(t.evidence_locator)}</small></td></tr>`;
  return `<!DOCTYPE html><html lang="ru"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TeaHouseMerge · Контроль разработки</title>
<style>
:root{color-scheme:light;--bg:#f4f4ef;--ink:#223b35;--muted:#53655d;--line:#d4ddd5;--card:white}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}main{max-width:1440px;margin:auto;padding:30px 22px}h1,h2,h3{line-height:1.2}h1{margin:8px 0;font-size:clamp(27px,4vw,42px)}h2{font-size:24px;margin:38px 0 12px}h3{font-size:17px}small{display:block;color:var(--muted);font-size:12px;margin-top:5px;overflow-wrap:anywhere}.eyebrow{font:600 12px/1.5 system-ui;letter-spacing:.09em;text-transform:uppercase;color:var(--muted)}a{color:#075841}a:focus-visible,summary:focus-visible,input:focus-visible{outline:3px solid #ad6724;outline-offset:3px}.header{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap}.refresh{display:inline-block;border:1px solid var(--line);padding:10px 14px;border-radius:7px;background:white}.banner{background:#f9e9c9;border:1px solid #cfa35f;padding:15px 18px;border-radius:10px;color:#663d12}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;margin-top:16px}.card,details{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;overflow-wrap:anywhere}.count{font-size:34px;font-weight:750;font-variant-numeric:tabular-nums}.badge{background:#e8efeb;border-radius:4px;padding:3px 6px;font:600 12px system-ui;white-space:normal}.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:8px}table{width:100%;border-collapse:collapse;background:white;min-width:800px;text-align:left}th,td{padding:12px;vertical-align:top;border-bottom:1px solid var(--line)}th{font-size:13px;color:var(--muted);background:#e8efeb}th:first-child{width:125px}tr:last-child td{border-bottom:0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}summary{cursor:pointer;font-weight:600}details{margin:10px 0}input{font:inherit;padding:10px;border:1px solid var(--line);border-radius:6px;width:min(100%,500px);margin:12px 0;background:white}nav{display:flex;gap:14px;flex-wrap:wrap;margin:14px 0}figure{margin:0;padding:10px;background:white;border:1px solid var(--line);border-radius:8px}figure img{width:100%;height:220px;object-fit:contain;background:#e8efeb}figcaption{overflow-wrap:anywhere;font-size:12px}footer{margin-top:40px;color:var(--muted)}[hidden]{display:none!important}
</style></head><body><main><div class="header"><div><div class="eyebrow">TeaHouseMerge / development only</div><h1>Контроль разработки</h1><p>Полезные факты, подтверждения и открытые ограничения.</p></div><a class="refresh" href="/">Обновить данные</a></div>
<nav aria-label="Разделы"><a href="#gates">Гейты</a><a href="#defects">Аудит</a><a href="#tasks">Задачи</a><a href="#requirements">Требования</a><a href="#evidence">Снимки</a></nav>
<h2>Направления разработки</h2><div class="scroll"><table><thead><tr><th>Направление</th><th>Фактический результат</th><th>Открыто</th><th>Свидетельство</th></tr></thead><tbody>${d.tracks.map(t=>`<tr><td>${e(t.name)}</td><td>${e(t.observed)}</td><td>${e(t.open)}</td><td>${e(t.evidence)}<small>${e(t.revision)}</small></td></tr>`).join("")}</tbody></table></div>
<h2>Визуальные дефекты</h2><p>Кандидат <code>${e(d.defects.candidateRevision)}</code></p>
<div class="scroll"><table><thead><tr><th>ID</th><th>Статус</th><th>Наблюдение</th><th>Причина и изменение</th><th>Регрессия</th></tr></thead><tbody>
${d.defects.defects.map(x=>`<tr><td>${e(x.id)}<small>${e(x.area)} · ${e(x.severity)}</small></td><td>${e(x.status)}</td><td>${e(x.observed)}</td><td>${e(x.cause)}<small>${e(x.change)}</small></td><td>${e(x.regression)}</td></tr>`).join("")}</tbody></table></div>
<div class="banner" id="gates"><b>Product acceptance: NOT_RUN.</b> Нет подписанной продуктовой приёмки. Никакой процент готовности не рассчитывается. Локальная квитанция: <b>${e(receiptStatus)}</b> — ${e(receiptNote)}.</div>
<div class="grid"><div class="card"><span class="eyebrow">HEAD</span><h3>${e(revision.slice(0,12))}</h3><small>${e(revision)}</small><p>${changes?'Рабочее дерево изменено':'Рабочее дерево чистое'}</p></div><div class="card"><span class="eyebrow">Реестр</span><div class="count">${r.requirements.length}</div>Требований (v${e(r.version)})</div><div class="card"><span class="eyebrow">Задачи</span><div class="count">${r.tasks.length}</div>${Object.entries(statusCounts).map(([state,n])=>`<small>${e(state)}: ${n}</small>`).join('')}</div><div class="card"><span class="eyebrow">Ключевые приёмки</span>${r.tasks.filter(t=>['T-A6','T-VISUAL-GATE'].includes(t.id)).map(t=>`<p><b>${e(t.id)}</b> — ${e(t.status)}<small>${e(t.blocker)}</small></p>`).join('')}</div></div>
<details><summary>Изменения рабочего дерева, квитанция и проверки</summary><pre>${e(changes||'Нет изменений')}</pre><p>Receipt revision: <code>${e(receipt?.revision)}</code>; timestamp: ${e(receipt?.timestamp_utc)}</p>${Array.isArray(receipt?.checks)?receipt.checks.map(c=>`<p><b>${e(c.id)}</b> — ${e(c.observed)} (exit ${e(c.exit_code)}) <small>${e(c.log)} · ${e(c.expected)}</small></p>`).join(''):'<p>Проверок нет.</p>'}</details>
<h2 id="defects">Выявленные разрывы</h2><p>Наблюдения из фактических отчётов; закрытие не выводится автоматически из наличия нового арта. Статус исторических дефектов требует повторной проверки.</p>
${audits.length?audits.map(a=>`<div class="card"><h3>${e(a.path)}</h3>${a.findings.length?a.findings.map(f=>`<p><span class="badge">${e(f.severity)}</span> ${e(f.observation)}<small>Проверить: ${e(f.criterion)}</small></p>`).join(''):'<p>Структурированные строки дефектов не найдены; см. весь отчёт.</p>'}<details><summary>Исходный отчёт (текст Markdown)</summary><pre>${e(a.source)}</pre></details></div>`).join(''):'<p>Отчёт отсутствует.</p>'}
<h2 id="tasks">Задачи и критерии</h2><label for="filter">Поиск по ID, названию, приоритету и статусу</label><br><input id="filter" type="search" placeholder="Например T-VISUAL или P0"><div class="scroll"><table id="task-table"><thead><tr><th>ID / владелец</th><th>Результат</th><th>Статус реестра</th><th>Критерий / проверка</th><th>Блокеры / подтверждение</th></tr></thead><tbody>${r.tasks.map(taskRow).join('')}</tbody></table></div>
<h2 id="requirements">Требования</h2><div class="scroll"><table><thead><tr><th>ID / приоритет</th><th>Контракт</th><th>Acceptance</th><th>Продукт</th><th>Spike / владелец</th></tr></thead><tbody>${r.requirements.map(q=>`<tr><td><b>${e(q.id)}</b><small>${e(q.priority)} · ${e(q.owner)}</small></td><td><b>${e(q.title)}</b><small>${e(q.contract)}</small></td><td>${e(q.acceptance)}</td><td><span class="badge">${e(q.product_status)}</span></td><td>${e(q.spike_status)}<small>Owner acceptance: ${e(q.user_acceptance)}</small></td></tr>`).join('')}</tbody></table></div>
<h2 id="evidence">Фактические снимки и артефакты</h2><p>Файлы найдены на диске при открытии страницы. Время модификации не доказывает ревизию или прохождение проверки. Снимки из архивов могут показывать старую версию.</p><label for="image-filter">Поиск файла / прогона</label><br><input id="image-filter" type="search" placeholder="Например baseline или 390x844">
<div class="grid" id="images">${images.map(i=>{const url='/image?path='+encodeURIComponent(i.path);return `<figure><a href="${e(url)}" target="_blank" rel="noopener"><img loading="lazy" src="${e(url)}" alt="${e(i.path)}"></a><figcaption><b>${e(i.group)}</b><br>${e(i.path)}<small>${e(i.mtime)}</small></figcaption></figure>`;}).join('')}</div><footer>Сгенерировано при запросе: ${e(new Date().toISOString())}. Только локальная разработка; независимое решение владельца хранится отдельно.</footer></main>
<script>function filter(id,selector){document.getElementById(id).addEventListener('input',e=>{const q=e.target.value.toLowerCase();document.querySelectorAll(selector).forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(q));});}filter('filter','#task-table tbody tr');filter('image-filter','#images figure');</script></body></html>`;
}

const server=http.createServer((req,res)=>{
  const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'"};
  try {
    if(req.method!=='GET') return res.writeHead(405,headers).end();
    const u=new URL(req.url,'http://127.0.0.1');
    if(u.pathname==='/') return res.writeHead(200,{...headers,'Content-Type':'text/html; charset=utf-8'}).end(render(snapshot()));
    if(u.pathname==='/image') {
      const path=u.searchParams.get('path')??'';
      const full=resolve(root,path), rel=relative(root,full);
      const allowed=(rel.startsWith('docs/visual-audit'+sep)||rel.startsWith('evidence'+sep))&&Object.hasOwn(allowedImageTypes,extname(full));
      if(!allowed || !existsSync(full)||realpathSync(full)!==full||!statSync(full).isFile()) return res.writeHead(404,headers).end();
      return res.writeHead(200,{...headers,'Content-Type':allowedImageTypes[extname(full)]}).end(readFileSync(full));
    }
    return res.writeHead(404,headers).end();
  } catch(err) {console.error(err);return res.writeHead(500,{...headers,'Content-Type':'text/plain; charset=utf-8'}).end('Не удалось прочитать локальные данные.');}
});
server.listen(Number(process.env.CONTROL_PORT??4174),'127.0.0.1',()=>console.log('Development control: http://127.0.0.1:'+server.address().port+'/'));
