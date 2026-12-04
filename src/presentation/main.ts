import { errors } from './messages.js';
import { art } from './art.js';
import { initial, ready, type Command } from '../core/model.js';
import { fixture as d } from '../content/fixture.js';
import { openSave } from '../platform/storage.js';
import { Session } from '../platform/session.js';
const el = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const grid = el('board'), message = el('message'), gen = el<HTMLButtonElement>('generate'), order = el<HTMLButtonElement>('order');
let session: Session;
let recovery = false;
let timer: number | undefined;
let selected: {
    cell: number;
    revision: number;
} | null = null;
let gesture: {
    from: number;
    id: number;
    revision: number;
    x: number;
    y: number;
} | null = null;
function render() { const s = session.snapshot; const active = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.cell : undefined; el('energy').textContent = String(s.energy); el('coins').textContent = String(s.coins); el('order-state').textContent = s.orderDone ? 'Выполнен' : ready(s, d) ? 'Готов к выдаче' : 'Нужна чашка чая'; order.disabled = s.orderDone || !ready(s, d); gen.disabled = s.energy < d.generator.cost; grid.replaceChildren(); s.board.forEach((item, i) => { const b = document.createElement('button'); b.type = 'button'; b.dataset.cell = String(i); b.className = 'cell' + (selected?.cell === i ? ' selected' : ''); b.disabled = (d.blocked as readonly number[]).includes(i); const name = item ? d.items[item.kind as keyof typeof d.items].title : b.disabled ? 'Закрыто' : 'Пусто'; b.setAttribute('aria-label', `${i + 1}: ${name}`); if (item) {
    b.innerHTML = art[item.kind] ?? '';
    const span = document.createElement('span');
    span.textContent = name;
    b.append(span);
}
else if (b.disabled)
    b.textContent = '×'; grid.append(b); }); if (active !== undefined)
    grid.querySelector<HTMLElement>(`[data-cell="${active}"]`)?.focus({ preventScroll: true }); schedule(); }
function schedule() { window.clearTimeout(timer); const deadline = session.snapshot.deadline; if (deadline !== null)
    timer = window.setTimeout(() => void dispatch({ type: 'tick' }), Math.min(2147483647, Math.max(100, deadline - Date.now()))); }
type Input = {
    type: 'move';
    from: number;
    to: number;
} | {
    type: 'generate' | 'order' | 'tick';
};
async function dispatch(input: Input, revision = session.snapshot.revision) { if (recovery)
    return; const result = await session.dispatch({ ...input, revision, now: Date.now() } as Command); if (result.ok) {
    if (input.type !== 'tick') {
        message.textContent = result.effect === 'merge' ? 'Получен новый предмет!' : result.effect === 'order' ? `Заказ выполнен. +${d.order.reward} монет` : result.effect === 'generate' ? `Предмет создан. −${d.generator.cost} энергия` : 'Предмет перемещён.';
        if (input.type === 'move' && result.effect === 'merge')
            grid.querySelector(`[data-cell="${input.to}"]`)?.animate([{ transform: 'scale(.86)' }, { transform: 'scale(1)' }], { duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 180 });
    }
}
else if (result.reason !== 'NO_CHANGE') {
    message.textContent = errors[result.reason] ?? 'Действие недоступно.';
    if (result.reason === 'SAVE') {
        recovery = true;
        window.clearTimeout(timer);
        gen.disabled = true;
        order.disabled = true;
        grid.inert = true;
        return;
    }
} if (input.type === 'tick' && !result.ok)
    schedule(); }
function cellAt(x: number, y: number) { const b = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-cell]'); return b && grid.contains(b) ? Number(b.dataset.cell) : null; }
function clearSelection() {
    if (selected === null)
        return;
    selected = null;
    render();
}
function choose(i: number) { if (selected === null) {
    if (session.snapshot.board[i]) {
        selected = { cell: i, revision: session.snapshot.revision };
        render();
    }
}
else {
    const { cell: from, revision } = selected;
    clearSelection();
    if (i !== from)
        void dispatch({ type: 'move', from, to: i }, revision);
} }
grid.addEventListener('pointerdown', e => { if (e.button !== 0 || gesture || session.busy)
    return; const from = cellAt(e.clientX, e.clientY); if (from === null)
    return; gesture = { from, id: e.pointerId, revision: session.snapshot.revision, x: e.clientX, y: e.clientY }; grid.setPointerCapture(e.pointerId); });
grid.addEventListener('pointerup', e => { const g = gesture; if (!g || g.id !== e.pointerId)
    return; gesture = null; const to = cellAt(e.clientX, e.clientY); if (to === null)
    return; if (Math.hypot(g.x - e.clientX, g.y - e.clientY) > 8 || g.from !== to) {
    clearSelection();
    void dispatch({ type: 'move', from: g.from, to }, g.revision);
}
else
    choose(to); });
function cancelGesture(e: PointerEvent) {
    if (gesture?.id === e.pointerId)
        gesture = null;
}
grid.addEventListener('pointercancel', cancelGesture);
grid.addEventListener('lostpointercapture', cancelGesture);
grid.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        gesture = null;
        clearSelection();
    }
});
grid.addEventListener('click', e => { if (e.detail !== 0)
    return; const b = (e.target as HTMLElement).closest<HTMLElement>('[data-cell]'); if (b)
    choose(Number(b.dataset.cell)); });
async function boot() { try {
    const saves = await openSave(d);
    session = new Session(await saves.loadOrCreate(initial(d, Date.now())), d, saves);
    session.subscribe(render);
    gen.textContent = `Собрать чай · −${d.generator.cost} энергия`;
    order.textContent = `Выдать · +${d.order.reward}`;
    gen.onclick = () => void dispatch({ type: 'generate' });
    order.onclick = () => void dispatch({ type: 'order' });
    document.addEventListener('visibilitychange', () => { if (!document.hidden)
        void dispatch({ type: 'tick' }); });
    render();
    void dispatch({ type: 'tick' });
    el('app').removeAttribute('inert');
}
catch {
    message.textContent = 'Сохранение недоступно или повреждено. Оно не было перезаписано. Перезагрузите страницу после восстановления доступа.';
} }
void boot();
