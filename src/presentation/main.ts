import { activateOrder } from './activate.js';
import { animateCommitted } from './feedback.js';
import { initial, ready, locked, currentOrder, currentRepair, currentDialogue, currentGuest, moveReason, chain, collectionReady, decorUnlocked, standing, hasUnlock, type Command, type State, type Standing } from '../core/model.js';
import { campaign as d } from '../content/campaign.js';
import { guestIdByName, itemKey, orderTitleKey, orderSpeechKey, orderReplyKey, guestNameKey, repairTitleKey, repairRoomKey, repairDialogueKey, collectionKey, decorKey, levelKey, unlockKey, dialogueSpeaker } from '../content/locales.js';
import { createTranslator } from './i18n.js';
import { openSave, SaveError, SAVE_ACCESS, SAVE_CONTENT } from '../platform/storage.js';
import { Session } from '../platform/session.js';
import { openPreferences, normalizePreferences, DEFAULT_PREFERENCES, type Preferences, type PreferencesPort } from '../platform/preferences.js';
import { Signals } from './audio.js';
import { reducedMotion, applyMotion, followSystemMotion } from './motion.js';
const el = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const grid = el('board'), message = el('message'), gen = el<HTMLButtonElement>('generate'), secondary = el<HTMLButtonElement>('generate-secondary'), order = el<HTMLButtonElement>('order');
const repair = el<HTMLButtonElement>('repair'), nextDialogue = el<HTMLButtonElement>('next-dialogue'), discard = el<HTMLButtonElement>('discard');
const pantryDialog = el<HTMLDialogElement>('pantry-dialog');
const collectionDialog = el<HTMLDialogElement>('collection-dialog');
const decorDialog = el<HTMLDialogElement>('decor-dialog');
const decorOpen = el<HTMLButtonElement>('decor-open'), decorClose = el<HTMLButtonElement>('decor-close');
const roomScene = el('room-scene'), placedDecor = roomScene.querySelector<HTMLElement>('.placed-decor')!;
const collectionOpen = el<HTMLButtonElement>('collection-open'), collectionClose = el<HTMLButtonElement>('collection-close');
const discardDialog = el<HTMLDialogElement>('discard-dialog');
let discardPending: {cell:number;revision:number} | null = null;
const pantryOpen = el<HTMLButtonElement>('pantry-open'), pantryStore = el<HTMLButtonElement>('pantry-store'), pantryClose = el<HTMLButtonElement>('pantry-close');
let session: Session;
let recovery = false;
let saves: Awaited<ReturnType<typeof openSave>> | null = null;
let timer: number | undefined;
let messageTimer: number | undefined;
let selected: { cell: number; revision: number } | null = null;
let gesture: { from: number; id: number; revision: number; x: number; y: number; kind: string | undefined; } | null = null;
let ghost: HTMLElement | null = null;
let dropTarget: HTMLElement | null = null;
// Preferences are their own record: they never enter State and never touch the revision.
let preferences: Preferences = { ...DEFAULT_PREFERENCES };
let preferencesPort: PreferencesPort | null = null;
const signals = new Signals();
// One translator, rebuilt when the player changes the language. Views ask for keys and
// never branch on the language; the count() form is the only place plurals are chosen.
let tr = createTranslator(preferences.language);
const cellElement = (i: number) => grid.querySelector<HTMLElement>(`[data-cell="${i}"]`);
const title = (kind: string) => tr.t(itemKey(kind));
const guestName = (id: string | undefined) => id === undefined ? tr.t(guestNameKey('may')) : tr.t(guestNameKey(id));
function tier(kind: string): number {
    let n = 1;
    while (true) {
        const previous = Object.entries(d.items).find(([, item]) => item.next === kind);
        if (!previous) return n;
        kind = previous[0]; n++;
    }
}
function itemArt(kind: string) {
    const span = document.createElement('span');
    span.className = 'item-art';
    span.dataset.art = kind;
    span.setAttribute('aria-hidden', 'true');
    return span;
}
// A portrait is a stable content reference; SVG guests and raster guests differ only
// by URL, so no guest is special-cased in CSS or presentation logic.
const ART_BASE = '/art/';
function setPortrait(element: HTMLElement, portrait: string) {
    element.dataset.portrait = portrait;
    const url = `url("${ART_BASE}${portrait}")`;
    if (element.style.backgroundImage !== url) element.style.backgroundImage = url;
}
function view(room: boolean) {
    el('board-view').hidden = room;
    el('room-view').hidden = !room;
    el('tab-board').setAttribute('aria-pressed', String(!room));
    el('tab-room').setAttribute('aria-pressed', String(room));
}
function renderLevel() {
    const st = standing(session.snapshot, d);
    const levels = d.campaign.progression!.levels;
    const base = levels[st.level - 1]!.xp;
    const name = tr.t(levelKey(st.level));
    el('level').textContent = tr.t('ui.level', { n: st.level });
    el('level-panel').setAttribute('aria-label', st.next !== null
        ? tr.t('ui.levelAria', { n: st.level, title: name, xp: st.xp, next: st.next, unit: tr.count('ui.xpPoint', st.next) })
        : tr.t('ui.levelAriaMax', { n: st.level, title: name, xp: st.xp, unit: tr.count('ui.xpPoint', st.xp) }));
    el('xp').textContent = st.next !== null ? tr.t('ui.xpProgress', { xp: st.xp, next: st.next }) : tr.t('ui.xpTotal', { xp: st.xp });
    const share = st.next !== null ? Math.max(0, Math.min(100, Math.round((st.xp - base) / (st.next - base) * 100))) : 100;
    el('xp-bar').style.width = `${share}%`;
}
// A recipe hint is an optional explanation of the next merge, never a gate on control.
function recipeHint(s: State): string {
    if (!hasUnlock(s, d, 'recipe-hint')) return '';
    const order = currentOrder(s, d);
    if (!order) return '';
    const available = s.board.map(i => i?.kind);
    const missing = order.needs.find(kind => {
        const pos = available.indexOf(kind);
        if (pos < 0) return true;
        available[pos] = undefined;
        return false;
    });
    if (!missing) return '';
    const prior = Object.keys(d.items).find(k => d.items[k as keyof typeof d.items].next === missing);
    return prior ? tr.t('ui.recipeHint', { missing: title(missing), prior: title(prior) }) : '';
}
// FR-12: a maker the player cannot afford says why instead of silently refusing. It keeps the
// `aria-disabled` semantics for assistive technology but stays clickable, so the click reaches
// the reducer, which refuses with reason ENERGY and spends nothing.
function setAffordable(button: HTMLButtonElement, unaffordable: boolean) {
    button.toggleAttribute('data-unaffordable', unaffordable);
    button.setAttribute('aria-disabled', String(unaffordable));
    button.disabled = false;
}
// FR-12: the wait for the next unit is part of the balance, not a hidden timer. It is shown only
// while something is actually refilling; at the cap there is nothing to wait for.
// One display-only ticker shows the seconds; it never dispatches and never touches state.
let refillTicker: number | undefined;
function renderRefill(s: State) {
    const note = el('energy-refill');
    const deadline = s.deadline;
    const waiting = s.energy < d.economy.cap && deadline !== null;
    if (!waiting) {
        note.hidden = true;
        note.textContent = '';
        if (refillTicker !== undefined) { window.clearInterval(refillTicker); refillTicker = undefined; }
        return;
    }
    const seconds = () => Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    note.hidden = false;
    note.textContent = tr.t('ui.energyRefill', { seconds: seconds() });
    if (refillTicker === undefined) {
        refillTicker = window.setInterval(() => {
            if (!session) return;
            const current = session.snapshot;
            if (current.energy >= d.economy.cap || current.deadline === null) { render(); return; }
            note.textContent = tr.t('ui.energyRefill', { seconds: Math.max(0, Math.ceil((current.deadline - Date.now()) / 1000)) });
        }, 1000);
    }
}
function render() {
    const s = session.snapshot, progress = s.progress!;
    if (selected && selected.revision !== s.revision) selected = null;
    if (gesture && gesture.revision !== s.revision) finishDrag();
    const active = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.cell : undefined;
    el('energy').textContent = String(s.energy);
    el('coins').textContent = String(s.coins);
    renderLevel();
    const current = currentOrder(s, d), eligible = ready(s, d), guest = currentGuest(s, d);
    el('order-name').textContent = current ? tr.t(orderTitleKey(current.id)) : tr.t('ui.allOrdersDone');
    el('order-guest').textContent = guest ? tr.t(guestNameKey(guest.id)) : tr.t(guestNameKey('may'));
    // The attribute is a stable id for styling, never a translated name.
    el('order-guest').dataset.guest = guest?.id ?? 'may';
    el('order-speech').textContent = current ? tr.t(orderSpeechKey(current.id))
        : (progress.orders >= d.campaign.orders.length ? tr.t('ui.guestsGone') : '');
    setPortrait(el('order-portrait'), guest?.portrait ?? 'host.webp');
    el('order-progress').textContent = `${Math.min(progress.orders + 1, d.campaign.orders.length)} / ${d.campaign.orders.length}`;
    el('order-state').textContent = !current ? tr.t('ui.orderServed') : eligible ? tr.t('ui.orderReadyToServe') : tr.t('ui.orderPrepare');
    order.disabled = !eligible;
    order.textContent = current ? tr.t('ui.serve', { n: current.reward }) : tr.t('ui.orderComplete');
    const needs = el('order-items');
    needs.replaceChildren();
    const available = s.board.map(i => i?.kind);
    for (const kind of current?.needs ?? []) {
        const entry = document.createElement('span');
        entry.className = 'order-item';
        const pos = available.indexOf(kind);
        entry.dataset.ready = String(pos >= 0);
        if (pos >= 0) available[pos] = undefined;
        entry.append(itemArt(kind));
        entry.title = title(kind);
        entry.setAttribute('role', 'img');
        entry.setAttribute('aria-label', tr.t('ui.orderItemAria', { name: title(kind), state: tr.t(pos >= 0 ? 'ui.orderItemReady' : 'ui.orderItemNeed') }));
        needs.append(entry);
    }
    // A maker the player cannot afford stays focusable and clickable on purpose: the click
    // carries the commit that states the reason (FR-12). A natively disabled button cannot
    // explain itself, and the core spends nothing on refusal.
    setAffordable(gen, s.energy < d.generator.cost);
    setAffordable(secondary, s.energy < d.campaign.secondary.cost);
    renderRefill(s);
    el('generate-cost').textContent = tr.t('ui.energyCost', { n: d.generator.cost, energy: tr.count('ui.energy', d.generator.cost) });
    el('generate-secondary-cost').textContent = tr.t('ui.energyCost', { n: d.campaign.secondary.cost, energy: tr.count('ui.energy', d.campaign.secondary.cost) });
    grid.style.setProperty('--cols', String(d.cols));
    grid.replaceChildren();
    s.board.forEach((item, i) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.dataset.cell = String(i);
        b.className = 'cell' + (selected?.cell === i ? ' selected' : '') + (locked(s, d, i) ? ' locked' : '');
        b.disabled = locked(s, d, i);
        const name = item ? title(item.kind) : b.disabled ? tr.t('ui.locked') : tr.t('ui.empty');
        b.setAttribute('aria-label', `${i + 1}: ${name}`);
        if (item) {
            b.dataset.kind = item.kind;
            b.append(itemArt(item.kind));
            const mark = document.createElement('span');
            mark.className = 'item-tier';
            mark.textContent = String(tier(item.kind)); b.append(mark);
        } else if (b.disabled) {
            const lock = document.createElement('span');
            lock.className = 'lock';
            lock.setAttribute('aria-hidden', 'true');
            b.append(lock);
        }
        grid.append(b);
    });
    if (active !== undefined) grid.querySelector<HTMLElement>(`[data-cell="${active}"]`)?.focus({ preventScroll: true });
    const task = currentRepair(s, d), dialogue = currentDialogue(s, d);
    const taskIndex = progress.repairs;
    const unlocked = task && progress.orders >= task.afterOrders && s.coins >= task.cost && !dialogue;
    repair.disabled = !unlocked;
    repair.textContent = task ? tr.t(repairTitleKey(taskIndex)) : tr.t('ui.teaHouseRestored');
    el('repair-cost').textContent = task ? tr.t('ui.energyCost', { n: task.cost, energy: tr.count('ui.coin', task.cost) }) : '';
    el('room-progress').textContent = `${progress.repairs} / ${d.campaign.repairs.length}`;
    el('room-name').textContent = progress.repairs === 0 ? tr.t('room.derelict') : tr.t(repairRoomKey(progress.repairs - 1));
    roomScene.dataset.stage = String(progress.repairs);
    renderDecor();
    // The speaker is fixed by the Russian canon; the translation only changes the line.
    const speakerId = dialogue ? dialogueSpeaker(progress.repairs - 1, progress.line) : undefined;
    const storyFace = document.querySelector<HTMLElement>('.story-face')!;
    storyFace.dataset.guest = speakerId ?? 'may';
    setPortrait(storyFace, d.campaign.guests.find(g => g.id === speakerId)?.portrait ?? 'host.webp');
    // The story paragraph carries only the story. A blocked repair is a state of the repair
    // button, so its reason lives in its own line: a talking portrait must not read out an
    // interface precondition (FR-02, F3).
    // The story block exists only while there is a story to tell. Its portrait, its paragraph
    // and its "next" button are one thing; a blocked repair is a different thing altogether.
    el('dialogue').textContent = dialogue ? tr.t(repairDialogueKey(progress.repairs - 1, progress.line)) : '';
    el('story').hidden = !dialogue;
    const repairState = el('repair-state');
    repairState.hidden = !task || Boolean(dialogue) || Boolean(unlocked);
    repairState.textContent = !repairState.hidden && task
        ? tr.t('ui.repairNeed', { n: task.afterOrders, orders: tr.count('ui.orderWord', task.afterOrders) })
        : '';
    el('room-hint').textContent = dialogue ? tr.t('ui.hintRoomDialogue')
        : unlocked ? tr.t('ui.hintRoomRepair', { repair: repair.textContent ?? '' })
        : task ? tr.t('ui.hintRoomWait')
        : tr.t('ui.hintRoomDone');
    nextDialogue.hidden = !dialogue;
    nextDialogue.disabled = !dialogue;
    el('tab-room').classList.toggle('available', Boolean(unlocked || dialogue));
    discard.disabled = !selected;
    renderPantry();
    renderCollection();
    const selectedKind = selected ? s.board[selected.cell]?.kind : undefined;
    // A hint must not tell the player to press a maker that cannot work right now (FR-12).
    const starved = s.energy < d.generator.cost && s.energy < d.campaign.secondary.cost;
    el('hint').textContent = selectedKind ? tr.t('ui.hintSelected', { name: title(selectedKind) })
        : unlocked ? tr.t('ui.hintRepair')
        : dialogue ? tr.t('ui.hintDialogue')
        : eligible ? tr.t('ui.hintOrder')
        : starved ? tr.t('ui.hintNoEnergy')
        : tr.t('ui.hintMerge') + recipeHint(s);
    renderOrderNext();
    schedule();
}
function renderOrderNext() {
    const s = session.snapshot, next = d.campaign.orders[(s.progress?.orders ?? 0) + 1];
    const element = el('order-next');
    const show = Boolean(next && hasUnlock(s, d, 'guest-preview') && currentOrder(s, d));
    element.hidden = !show;
    element.textContent = show ? tr.t('ui.nextGuest', { guest: guestName(next!.guest), title: tr.t(orderTitleKey(next!.id)) }) : '';
}
function renderPantry() {
    const pantry = session.snapshot.pantry!;
    const occupied = pantry.filter(Boolean).length;
    el('pantry-count').textContent = String(occupied);
    el('pantry-summary').textContent = tr.t('ui.pantrySummary', { n: occupied, total: pantry.length, places: tr.count('ui.place', pantry.length) });
    pantryStore.disabled = !selected || occupied === pantry.length;
    const selectedItem = selected ? session.snapshot.board[selected.cell] : null;
    pantryStore.textContent = selectedItem ? tr.t('ui.storeSelected', { name: title(selectedItem.kind) }) : tr.t('ui.selectItem');
    const slots = el('pantry-slots');
    const focused = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.slot : undefined;
    slots.replaceChildren();
    pantry.forEach((item, i) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'pantry-slot';
        button.dataset.slot = String(i);
        button.disabled = !item;
        button.setAttribute('aria-label', item ? tr.t('ui.retrieve', { name: title(item.kind) }) : tr.t('ui.freeSlot'));
        if (item) {
            button.append(itemArt(item.kind));
            button.dataset.kind = item.kind;
            const mark = document.createElement('span');
            mark.className = 'item-tier';
            mark.textContent = String(tier(item.kind));
            button.append(mark);
        }
        slots.append(button);
    });
    if (focused !== undefined) {
        const button = slots.querySelector<HTMLButtonElement>(`[data-slot="${focused}"]`);
        if (button && !button.disabled) button.focus();
        else if (pantryDialog.open) pantryClose.focus();
    }
}

function renderCollection() {
    const s = session.snapshot, discovery = s.discovery!;
    const total = Object.keys(d.items).length;
    el('collection-count').textContent = `${discovery.known.length}/${total}`;
    collectionOpen.setAttribute('aria-label', tr.t('ui.albumAria', { n: discovery.known.length, total }));
    el('collection-summary').textContent = tr.t('ui.albumSummary', { n: discovery.known.length, total, findings: tr.count('ui.finding', total) });
    el('collection-history').hidden = discovery.history === 'complete';
    const groups = el('collection-groups');
    const focused = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.collectionId : undefined;
    groups.replaceChildren();
    for (const definition of d.campaign.collections) {
        const kinds = chain(d,definition.root);
        const section = document.createElement('section');
        section.className = 'collection-group';
        const heading = document.createElement('h3');
        heading.textContent = tr.t(collectionKey(definition.id));
        const summary = document.createElement('p');
        summary.textContent = `${kinds.filter(k => discovery.known.includes(k)).length} / ${kinds.length}`;
        summary.className = 'collection-subtitle';
        const items = document.createElement('ol');
        items.className = 'collection-items';
        kinds.forEach((kind,i) => {
            const li = document.createElement('li');
            li.className = 'collection-item';
            const known = discovery.known.includes(kind);
            const artBox = document.createElement('span');
            artBox.className = 'collection-art-box';
            if (known) artBox.append(itemArt(kind));
            else {
                artBox.classList.add('unknown');
                artBox.textContent = '?';
                artBox.setAttribute('aria-hidden','true');
            }
            const label = document.createElement('span');
            label.className = 'collection-label';
            // Without the album unlock an unknown tier stays hidden; with it the name is shown
            // as a goal, while the artwork and the discovery state remain unchanged.
            label.textContent = known ? title(kind) : hasUnlock(s, d, 'album-hints') ? tr.t('ui.notFound', { name: title(kind) }) : tr.t('ui.hidden');
            li.append(artBox,label);
            li.setAttribute('aria-label', tr.t('ui.tierAria', { n: i + 1, state: known ? label.textContent : hasUnlock(s, d, 'album-hints') ? tr.t('ui.tierMissing', { name: title(kind) }) : tr.t('ui.tierUnconfirmed') }));
            items.append(li);
        });
        const claim = document.createElement('button');
        claim.type = 'button';
        claim.dataset.collectionId = definition.id;
        claim.className = 'collection-claim';
        claim.disabled = !collectionReady(s,d,definition.id);
        claim.textContent = discovery.claimed.includes(definition.id) ? tr.t('ui.rewardClaimed') : tr.t('ui.reward', { n: definition.reward, coins: tr.count('ui.coin', definition.reward) });
        section.append(heading,summary,items,claim);
        groups.append(section);
    }
    collectionOpen.classList.toggle('collection-available', d.campaign.collections.some(c => collectionReady(s,d,c.id)));
    if (focused) {
        const next = Array.from(groups.querySelectorAll<HTMLButtonElement>('[data-collection-id]')).find(b=>b.dataset.collectionId===focused);
        if (next && !next.disabled) next.focus();
        else if (collectionDialog.open) collectionClose.focus();
    }
}

function positionDecor() {
    if (placedDecor.hidden) return;
    const anchor = d.campaign.decorations.anchors.find(a => a.stage === session.snapshot.progress!.repairs);
    const { width, height } = roomScene.getBoundingClientRect();
    if (!anchor || !width || !height) return;
    // Source images are 800×1200 and the scene is center 57% / cover.
    const artWidth = Math.max(width, height * 2 / 3);
    const artHeight = artWidth * 3 / 2;
    placedDecor.style.setProperty('--decor-x', `${(width-artWidth)/2 + artWidth*anchor.x/100}px`);
    placedDecor.style.setProperty('--decor-y', `${(height-artHeight)*0.57 + artHeight*anchor.y/100}px`);
    placedDecor.style.setProperty('--decor-width', `${artWidth*anchor.width/100}px`);
}

function renderDecor() {
    const s = session.snapshot;
    const unlocked = decorUnlocked(s,d);
    const current = d.campaign.decorations.options.find(o => o.id === s.decor);
    el('decor-control').hidden = !unlocked;
    decorOpen.disabled = !unlocked;
    el('decor-choice').textContent = current ? tr.t(decorKey(current.id)) : tr.t('ui.noDecor');
    placedDecor.hidden = !unlocked || !current;
    if (current) placedDecor.dataset.decor = current.id;
    else delete placedDecor.dataset.decor;
    positionDecor();
    if (!decorDialog.open) return;
    renderDecorOptions();
}

function renderDecorOptions() {
    const options = el('decor-options');
    const current = session.snapshot.decor;
    const focused = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.choice : undefined;
    options.replaceChildren();
    for (const option of d.campaign.decorations.options) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'decor-option';
        button.dataset.choice = option.id;
        button.setAttribute('aria-pressed', String(current === option.id));
        const preview = document.createElement('span');
        preview.className = 'decor-preview';
        preview.dataset.decor = option.id;
        preview.setAttribute('aria-hidden','true');
        const label = document.createElement('span');
        label.textContent = tr.t(decorKey(option.id));
        button.append(preview,label);
        options.append(button);
    }
    const none = document.createElement('button');
    none.type = 'button';
    none.className = 'decor-option';
    none.dataset.choice = 'none';
    none.setAttribute('aria-pressed', String(current === undefined));
    none.textContent = tr.t('ui.noDecor');
    options.append(none);
    if (focused) Array.from(options.querySelectorAll<HTMLButtonElement>('button')).find(b=>b.dataset.choice===focused)?.focus();
}

// The next level's unlocks are content titles; the toast names what became available.
function grantedLabel(before: Standing, after: Standing): string {
    const fresh = after.unlocks.filter(id => !before.unlocks.includes(id));
    if (!fresh.length) return '';
    const titles = fresh.map(id => tr.t(unlockKey(id)));
    return ` · ${titles.join(', ')}`;
}

// Settings are shown, not spoken: they never use #message, so gameplay feedback is unchanged.
const settingsDialog = el<HTMLDialogElement>('settings-dialog');
const settingsOpen = el<HTMLButtonElement>('settings-open'), settingsClose = el<HTMLButtonElement>('settings-close');
const soundToggle = el<HTMLButtonElement>('settings-sound'), motionToggle = el<HTMLButtonElement>('settings-motion');
const volumeInput = el<HTMLInputElement>('settings-volume');
const langRu = el<HTMLButtonElement>('settings-lang-ru'), langEn = el<HTMLButtonElement>('settings-lang-en');
function renderSettings() {
    langRu.setAttribute('aria-pressed', String(preferences.language === 'ru'));
    langEn.setAttribute('aria-pressed', String(preferences.language === 'en'));
    // The row label and each button name the language in the current interface language, so
    // the whole panel is readable in one language and EN mode holds no Cyrillic at all.
    el('settings-language-label').textContent = tr.t('ui.language');
    langRu.textContent = tr.t('ui.langRu');
    langEn.textContent = tr.t('ui.langEn');
    langRu.setAttribute('aria-label', tr.t('ui.langRuAria'));
    langEn.setAttribute('aria-label', tr.t('ui.langEnAria'));
    soundToggle.setAttribute('aria-pressed', String(preferences.sound));
    soundToggle.textContent = tr.t(preferences.sound ? 'ui.soundOn' : 'ui.soundOff');
    // The visible row label plus the state make one unambiguous accessible name.
    soundToggle.setAttribute('aria-label', tr.t('ui.soundAria', { state: tr.t(preferences.sound ? 'ui.soundOn' : 'ui.soundOff') }));
    volumeInput.value = String(preferences.volume);
    el('settings-volume-value').textContent = `${preferences.volume}%`;
    volumeInput.disabled = !preferences.sound;
    const reduced = reducedMotion();
    motionToggle.setAttribute('aria-pressed', String(preferences.motion === 'reduce'));
    motionToggle.textContent = tr.t(preferences.motion === 'reduce' ? 'ui.motionOn' : 'ui.motionOff');
    motionToggle.setAttribute('aria-label', tr.t('ui.motionAria', { state: tr.t(preferences.motion === 'reduce' ? 'ui.motionOn' : 'ui.motionOff') }));
    el('settings-motion-note').textContent = reduced ? tr.t('ui.motionReduced') : tr.t('ui.motionFull');
}
// Static markup carries keys, so switching the language never needs a reload or a second
// copy of the page: every [data-i18n] node is rewritten and the document language follows.
function applyStaticText() {
    document.documentElement.lang = tr.locale;
    document.title = tr.t('ui.title');
    for (const node of document.querySelectorAll<HTMLElement>('[data-i18n]')) {
        const key = node.dataset.i18n;
        if (key) node.textContent = tr.t(key);
    }
    for (const node of document.querySelectorAll<HTMLElement>('[data-i18n-aria]')) {
        const key = node.dataset.i18nAria;
        if (key) node.setAttribute('aria-label', tr.t(key));
    }
}
// Applying the language is presentation-only: the snapshot, the revision and the record
// stay exactly as they were, and everything on screen is redrawn from the same state.
function applyLanguage() {
    tr = createTranslator(preferences.language);
    applyStaticText();
    renderSettings();
    if (session) render();
}
// Persisting a preference is best effort for this session: a failed write still applies
// to the running game, and the next reload simply falls back to the last stored record.
function savePreferences() {
    const next = preferences;
    if (preferencesPort) void preferencesPort.save(next).catch(() => { if (settingsDialog.open) el('settings-message').textContent = tr.t('ui.prefsNotSaved'); });
}
function setPreferences(change: Partial<Preferences>) {
    preferences = normalizePreferences({ ...preferences, ...change });
    applyMotion(preferences.motion);
    signals.configure(preferences.sound, preferences.volume);
    renderSettings();
    if (settingsDialog.open) el('settings-message').textContent = '';
}
// A cue is only ever attempted after a real gesture; muted play is a no-op with no nodes.
function cue(kind: Parameters<Signals['play']>[0]) { signals.play(kind); }
settingsOpen.onclick = () => {
    if (recovery || settingsDialog.open) return;
    renderSettings();
    el('settings-message').textContent = '';
    settingsDialog.showModal();
    settingsClose.focus();
};
settingsClose.onclick = () => settingsDialog.close();
soundToggle.onclick = () => {
    setPreferences({ sound: !preferences.sound });
    savePreferences();
    // Enabling sound is itself a user gesture, so the graph can be created right here.
    if (preferences.sound) { signals.unlock(); cue('preview'); }
};
volumeInput.oninput = () => setPreferences({ volume: Number(volumeInput.value) });
volumeInput.onchange = () => { savePreferences(); if (preferences.sound) cue('preview'); };
motionToggle.onclick = () => { setPreferences({ motion: preferences.motion === 'reduce' ? 'system' : 'reduce' }); savePreferences(); };
// The language is applied immediately (no reload) and saved in the same preferences record.
// Focus stays on the button that was pressed, so the switch is usable from the keyboard.
function chooseLanguage(language: 'ru' | 'en') {
    if (preferences.language === language) return;
    setPreferences({ language });
    applyLanguage();
    savePreferences();
    (language === 'ru' ? langRu : langEn).focus();
}
langRu.onclick = () => chooseLanguage('ru');
langEn.onclick = () => chooseLanguage('en');
settingsDialog.addEventListener('close', () => {
    savePreferences();
    el('settings-message').textContent = '';
    // Returning focus to the control that opened the panel keeps keyboard use predictable.
    if (!recovery) settingsOpen.focus();
});

// FR-24: a record this version cannot read is not an access problem, and it must not be a
// dead end. The controls live in the header, outside #app, because #app is inert here.
//
// R9: a write that fails mid-game lands in the same inert state. Access failures are fixed by
// reloading once access returns, so that path gets the reload control and no destructive one.
function offerRecovery(mode: 'content' | 'access' = 'content') {
    const box = el('save-recovery');
    const copy = el<HTMLButtonElement>('save-copy');
    const reset = el<HTMLButtonElement>('save-reset');
    const confirm = el<HTMLButtonElement>('save-reset-confirm');
    const reload = el<HTMLButtonElement>('save-reload');
    const note = el('save-recovery-note');
    box.hidden = false;
    // Only an unreadable record is the player's to discard. With access gone, the record is
    // fine, so offering to delete it would be wrong.
    const content = mode === 'content';
    copy.hidden = !content;
    reset.hidden = !content;
    confirm.hidden = true;
    note.hidden = true;
    reload.onclick = () => window.location.reload();
    copy.onclick = async () => {
        if (!saves) return;
        const raw = await saves.readRaw();
        const blob = new Blob([JSON.stringify(raw, null, 1)], { type: 'application/json' });
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = 'teahouse-save.json';
        link.click();
        URL.revokeObjectURL(link.href);
    };
    reset.onclick = () => {
        // Arming is not deleting: the copy stays available until the player confirms.
        note.textContent = tr.t('ui.saveResetNote');
        note.hidden = false;
        confirm.hidden = false;
        reset.hidden = true;
        confirm.focus();
    };
    confirm.onclick = async () => {
        if (!saves) return;
        confirm.disabled = true;
        await saves.reset();
        note.textContent = tr.t('ui.saveResetDone');
        // R4: the app never reloads on its own; the player decides when to enter the new profile.
        el('settings-open').focus();
    };
}

function showMessage(text: string, persistent = false) {    window.clearTimeout(messageTimer);
    message.textContent = persistent || (!pantryDialog.open && !collectionDialog.open && !decorDialog.open && !settingsDialog.open) ? text : '';
    el('decor-message').textContent = decorDialog.open ? text : '';
    el('collection-message').textContent = collectionDialog.open ? text : '';
    el('pantry-message').textContent = pantryDialog.open ? text : '';
    if (!persistent) messageTimer = window.setTimeout(() => {
        message.textContent = '';
        el('pantry-message').textContent = '';
        el('collection-message').textContent = '';
        el('decor-message').textContent = '';
    }, 3200);
}
function schedule() {
    window.clearTimeout(timer);
    const deadline = session.snapshot.deadline;
    if (deadline !== null) {
        const delay = Math.min(2147483647, Math.max(100, deadline - Date.now()));
        timer = window.setTimeout(() => void dispatch({ type: 'tick' }), delay);
    }
}

// The served guest answers on the board screen itself: who came, what was asked and
// whether it was accepted. Presentation-only; the reward always came from the commit.
let reactionTimer: number | undefined;
function showReaction(guestName: string, portrait: string, text: string) {
    const panel = el('guest-reaction');
    el('reaction-guest').textContent = guestName;
    // The guest speaks in their own words; the amount is stated once, by the system toast.
    el('reaction-text').textContent = text;
    setPortrait(el('reaction-face'), portrait);
    panel.hidden = false;
    window.clearTimeout(reactionTimer);
    reactionTimer = window.setTimeout(() => hideReaction(), 8000);
}
function hideReaction() {
    window.clearTimeout(reactionTimer);
    el('guest-reaction').hidden = true;
}

type Input =
    | { type: 'move'; from: number; to: number }
    | { type: 'generate'; generator?: 'secondary' }
    | { type: 'order' | 'tick' | 'repair' | 'dialogue' }
    | { type: 'discard' | 'store'; cell: number }
    | { type: 'retrieve'; slot: number }
    | { type: 'claim'; collection: string }
    | { type: 'decorate'; decor: string | null };

async function dispatch(input: Input, revision = session.snapshot.revision) {
    if (recovery) return;
    const previous = session.snapshot;
    const previousOrder = currentOrder(previous, d);
    const previousGuest = currentGuest(previous, d);
    const result = await session.dispatch({ ...input, revision, now: Date.now() } as Command);
    if (result.ok) {
        animateCommitted(previous, result.state, result.effect, d);
        if (result.effect === 'decorate' && decorDialog.open) decorDialog.close();
        if (result.effect === 'order' && previousOrder) {
            // One reward is already committed; show exactly that guest's reaction once.
            const reacting = previousGuest?.id ?? guestIdByName[previousOrder.guest ?? ''];
            showReaction(guestName(reacting), previousGuest?.portrait ?? 'host.webp',
                tr.t(orderReplyKey(previousOrder.id)));
        }
        const discovered = (result.state.discovery?.known.length ?? 0) > (previous.discovery?.known.length ?? 0);
        const generatedCost = input.type === 'generate' && input.generator === 'secondary' ? d.campaign.secondary.cost : d.generator.cost;
        const claimedCoins = result.state.coins - previous.coins;
        const rewardCoins = previousOrder?.reward ?? 0;
        const feedback: Record<string, string> = {
            merge: tr.t(discovered ? 'ui.feedback.newDiscovery' : 'ui.feedback.newItem'),
            order: tr.t('ui.feedback.order', { n: rewardCoins, coins: tr.count('ui.coin', rewardCoins) }),
            generate: tr.t('ui.feedback.generate', {
                what: tr.t(discovered ? 'ui.feedback.discovery' : 'ui.feedback.itemCreated'),
                cost: generatedCost, energy: tr.count('ui.energy', generatedCost) }),
            repair: tr.t('ui.feedback.repair'),
            discard: tr.t('ui.feedback.discard'),
            store: tr.t('ui.feedback.store'),
            retrieve: tr.t('ui.feedback.retrieve'),
            claim: tr.t('ui.feedback.claim', { n: claimedCoins, coins: tr.count('ui.coin', claimedCoins) }),
            decorate: tr.t(result.state.decor ? 'ui.feedback.decorateOn' : 'ui.feedback.decorateOff'),
            dialogue: tr.t('ui.feedback.dialogue'),
            move: tr.t('ui.feedback.move'),
            tick: '',
        };
        if (input.type !== 'tick') {
            const before = standing(previous, d), after = standing(result.state, d);
            const line = feedback[result.effect] ?? '';
            // A new level is announced through the existing polite status line, after the
            // action's own text. No modal and no blocking of an already-clear action.
            showMessage(after.level > before.level
                ? tr.t('ui.levelUp', { line, n: after.level, title: tr.t(levelKey(after.level)), unlocks: grantedLabel(before, after) })
                : line);
            // Cues follow the same committed result; muted or locked audio simply returns false.
            if (result.effect === 'order') cue('order');
            if (after.level > before.level) cue('level');
        }
        if (input.type === 'move' && !reducedMotion()) {
            cellElement(input.to)?.animate(
                [{ transform: 'scale(.88)' }, { transform: 'scale(1.06)' }, { transform: 'scale(1)' }],
                { duration: result.effect === 'merge' ? 230 : 130 }
            );
        }
    } else if (result.reason !== 'NO_CHANGE') {
        showMessage(tr.t(`error.${result.reason}`) || tr.t('ui.actionUnavailable'), result.reason === 'SAVE');
        // A save in flight is not a refusal: no error cue for BUSY.
        if (result.reason !== 'BUSY') cue('error');
        if (input.type === 'move' && !reducedMotion()) {
            cellElement(input.to)?.animate(
                [{ transform: 'translateX(0)' }, { transform: 'translateX(3px)' }, { transform: 'translateX(-3px)' }, { transform: 'translateX(0)' }],
                { duration: 180 }
            );
        }
        if (result.reason === 'SAVE') {
            recovery = true;
            window.clearTimeout(timer);
            finishDrag();
            if (pantryDialog.open) pantryDialog.close();
            if (collectionDialog.open) collectionDialog.close();
            if (decorDialog.open) decorDialog.close();
            if (settingsDialog.open) settingsDialog.close();
            collectionOpen.disabled = true;
            if (discardDialog.open) discardDialog.close();
            el('app').setAttribute('inert', '');
            // R9: the record was not damaged, access was lost — reload is the whole remedy.
            offerRecovery('access');
            flushChoices();
            return;
        }
    }
    if (input.type === 'tick' && !result.ok) schedule();
    // The write window is closed: anything the player touched meanwhile is applied now.
    flushChoices();
}

function cellAt(x: number, y: number) {
    const b = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-cell]');
    return b && grid.contains(b) ? Number(b.dataset.cell) : null;
}

function clearSelection() {
    if (selected === null) return;
    selected = null;
    render();
}

// A cell activation that arrives while a commit is still writing is queued, not dropped.
// The write window is one IndexedDB round trip; on a slow device a quick second tap lands
// inside it and used to vanish with no message at all (VIS-13, seen as CI e2e failure).
const queuedChoices: number[] = [];

function flushChoices() {
    if (recovery) { queuedChoices.length = 0; return; }
    while (queuedChoices.length && !session.busy && !recovery) choose(queuedChoices.shift()!);
}

function choose(i: number) {
    if (recovery) return;
    if (session.busy) {
        // Bounded: a stuck commit must not grow the queue without limit.
        if (queuedChoices.length < 8) queuedChoices.push(i);
        return;
    }
    if (selected === null) {
        if (session.snapshot.board[i]) {
            selected = { cell: i, revision: session.snapshot.revision };
            render();
        }
    } else {
        const { cell: from, revision } = selected;
        clearSelection();
        if (i !== from) void dispatch({ type: 'move', from, to: i }, revision);
    }
}

function finishDrag() {
    ghost?.remove();
    ghost = null;
    dropTarget?.classList.remove('drop-target', 'drop-invalid');
    dropTarget = null;
    grid.querySelector('.drag-source')?.classList.remove('drag-source');
}
grid.addEventListener('pointerdown', e => {
    if (e.button !== 0 || gesture || session.busy || recovery) return;
    const from = cellAt(e.clientX, e.clientY);
    if (from === null) return;
    gesture = { from, id: e.pointerId, revision: session.snapshot.revision, x: e.clientX, y: e.clientY, kind: session.snapshot.board[from]?.kind };
    grid.setPointerCapture(e.pointerId);
});
grid.addEventListener('pointermove', e => {
    const g = gesture;
    if (!g || g.id !== e.pointerId || !g.kind || g.revision !== session.snapshot.revision) return;
    if (!ghost && Math.hypot(g.x - e.clientX, g.y - e.clientY) <= 8) return;
    if (!ghost) {
        ghost = document.createElement('div');
        ghost.className = 'drag-ghost';
        ghost.style.position = 'fixed';
        ghost.style.pointerEvents = 'none';
        ghost.style.zIndex = '100';
        const size = cellElement(g.from)?.getBoundingClientRect().width ?? 56;
        ghost.style.width = ghost.style.height = `${size}px`;
        ghost.append(itemArt(g.kind));
        document.body.append(ghost);
        cellElement(g.from)?.classList.add('drag-source');
    }
    ghost.style.left = `${e.clientX}px`;
    ghost.style.top = `${e.clientY}px`;
    ghost.style.transform = 'translate(-50%, -50%)';
    const to = cellAt(e.clientX, e.clientY);
    const target = to !== null && to !== g.from ? cellElement(to) : null;
    if (target !== dropTarget) {
        dropTarget?.classList.remove('drop-target', 'drop-invalid');
        dropTarget = target;
        if (target && to !== null) target.classList.add(moveReason(session.snapshot, d, g.from, to) ? 'drop-invalid' : 'drop-target');
    }
});
grid.addEventListener('pointerup', e => {
    const g = gesture;
    if (!g || g.id !== e.pointerId) return;
    gesture = null;
    const to = cellAt(e.clientX, e.clientY);
    const moved = Boolean(ghost) || Math.hypot(g.x - e.clientX, g.y - e.clientY) > 8;
    finishDrag();
    if (to === null) {
        if (moved) showMessage(tr.t('ui.moveCancelled'));
        return;
    }
    if (moved || g.from !== to) {
        clearSelection();
        if (g.from !== to) void dispatch({ type: 'move', from: g.from, to }, g.revision);
    } else choose(to);
});
function cancelGesture(e: PointerEvent) {
    if (gesture?.id === e.pointerId) {
        gesture = null;
        if (ghost) showMessage(tr.t('ui.moveCancelled'));
        finishDrag();
    }
}
grid.addEventListener('pointercancel', cancelGesture);
grid.addEventListener('lostpointercapture', cancelGesture);
grid.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        gesture = null;
        finishDrag();
        clearSelection();
    }
});
grid.addEventListener('click', e => {
    if (e.detail !== 0) return;
    const b = (e.target as HTMLElement).closest<HTMLElement>('[data-cell]');
    if (b) choose(Number(b.dataset.cell));
});

async function boot() {
    // Preferences load first and independently: a broken settings record must not stop the game,
    // and a broken progress record must not stop the panel from showing its stored values.
    try {
        preferencesPort = await openPreferences();
        preferences = await preferencesPort.load();
    } catch {
        preferences = { ...DEFAULT_PREFERENCES };
    }
    applyMotion(preferences.motion);
    signals.configure(preferences.sound, preferences.volume);
    // The stored language is applied before the first frame, so a returning player never
    // sees a flash of the other language and `lang`/the title match what is on screen.
    tr = createTranslator(preferences.language);
    applyStaticText();
    renderSettings();
    followSystemMotion(() => { applyMotion(preferences.motion); renderSettings(); });
    // The audio graph is created only by a real gesture, and only while sound is enabled.
    const unlockAudio = () => {
        if (!preferences.sound) return;
        signals.unlock();
        document.removeEventListener('pointerdown', unlockAudio, true);
        document.removeEventListener('keydown', unlockAudio, true);
    };
    document.addEventListener('pointerdown', unlockAudio, true);
    document.addEventListener('keydown', unlockAudio, true);
    try {
        saves = await openSave(d, 'teahouse-garden');
        session = new Session(await saves.loadOrCreate(initial(d, Date.now())), d, saves);        session.subscribe(render);
        gen.onclick = () => void dispatch({ type: 'generate' });
        secondary.onclick = () => void dispatch({ type: 'generate', generator: 'secondary' });
        activateOrder(order, () => void dispatch({ type: 'order' }));
        repair.onclick = e => { if (e.detail <= 1) void dispatch({ type: 'repair' }); };
        nextDialogue.onclick = e => { if (e.detail <= 1) void dispatch({ type: 'dialogue' }); };
        discard.onclick = () => {
            if (!selected || discardDialog.open || session.busy || recovery) return;
            const item = session.snapshot.board[selected.cell];
            if (!item) return;
            discardPending = { ...selected };
            el('discard-question').textContent = title(item.kind);
            discardDialog.showModal();
            el('discard-cancel').focus();
        };
        el('discard-cancel').onclick = () => discardDialog.close();
        el('discard-confirm').onclick = () => {
            if (!discardPending) return;
            const { cell, revision } = discardPending;
            discardPending = null;
            discardDialog.close();
            clearSelection();
            void dispatch({ type: 'discard', cell }, revision);
        };
        discardDialog.addEventListener('close', () => { discardPending = null; });
        decorOpen.onclick = () => {
            if (recovery || decorDialog.open || !decorUnlocked(session.snapshot,d)) return;
            renderDecorOptions();
            decorDialog.showModal();
            decorClose.focus();
        };
        decorClose.onclick = () => decorDialog.close();
        decorDialog.addEventListener('close', () => { el('decor-message').textContent = ''; });
        el('decor-options').addEventListener('click', e => {
            const b = (e.target as HTMLElement).closest<HTMLButtonElement>('[data-choice]');
            if (!b?.dataset.choice || session.busy || recovery) return;
            const id = b.dataset.choice === 'none' ? null : b.dataset.choice;
            if ((id ?? undefined) === session.snapshot.decor) { decorDialog.close(); return; }
            void dispatch({ type: 'decorate', decor: id });
        });
        new ResizeObserver(positionDecor).observe(roomScene);
        collectionOpen.onclick = () => {
            if (recovery || collectionDialog.open) return;
            renderCollection();
            collectionDialog.showModal();
            collectionClose.focus();
        };
        collectionClose.onclick = () => collectionDialog.close();
        collectionDialog.addEventListener('close', () => { el('collection-message').textContent = ''; });
        el('collection-groups').addEventListener('click', e => {
            const b = (e.target as HTMLElement).closest<HTMLButtonElement>('[data-collection-id]');
            if (b && !b.disabled && b.dataset.collectionId) void dispatch({ type: 'claim', collection: b.dataset.collectionId });
        });
        pantryOpen.onclick = () => {
            if (recovery || pantryDialog.open) return;
            renderPantry();
            pantryDialog.showModal();
            pantryClose.focus();
        };
        pantryClose.onclick = () => pantryDialog.close();
        pantryDialog.addEventListener('close', () => { el('pantry-message').textContent = ''; });
        pantryStore.onclick = () => {
            if (selected) void dispatch({ type: 'store', cell: selected.cell }, selected.revision);
        };
        el('pantry-slots').addEventListener('click', e => {
            const button = (e.target as HTMLElement).closest<HTMLButtonElement>('[data-slot]');
            if (button && !button.disabled) void dispatch({ type: 'retrieve', slot: Number(button.dataset.slot) });
        });
        el('tab-board').onclick = () => view(false);
        el('tab-room').onclick = () => {
            gesture = null;
            finishDrag();
            clearSelection();
            view(true);
        };
        document.addEventListener('visibilitychange', () => {
            if (!document.hidden) void dispatch({ type: 'tick' });
        });
        view(Boolean(currentDialogue(session.snapshot, d)));
        render();
        void dispatch({ type: 'tick' });
        el('app').removeAttribute('inert');
        collectionOpen.disabled = false;
    } catch (e) {
        console.error(e);
        // FR-24: access and content are different problems with different remedies.
        const cause = e instanceof SaveError ? e.cause : null;
        if (cause === SAVE_CONTENT) {
            showMessage(tr.t('ui.saveUnreadable'), true);
            offerRecovery('content');
        } else {
            // A known access failure can be named exactly; only a genuinely unclassified
            // error keeps the cautious combined wording.
            showMessage(tr.t(cause === SAVE_ACCESS ? 'ui.saveNoAccess' : 'ui.saveUnavailable'), true);
            // R9: "reload once access is restored" is advice the player cannot act on while
            // every control sits inside an inert #app.
            offerRecovery('access');
        }
    }
}
void boot();
