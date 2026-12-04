import { useEffect, useRef, useState, useSyncExternalStore, type MouseEvent, type PointerEvent } from 'react';
import { flushSync } from 'react-dom';
import { createRoot } from 'react-dom/client';
import { initial, ready, type Command, type State } from '../core/model.js';
import { fixture } from '../content/fixture.js';
import { Session } from '../platform/session.js';
import { openSave } from '../platform/storage.js';
import { errors } from './messages.js';
import { animateRoom, boardSprites, workload, type SceneView } from './renderers/scene.js';

const adapters = {
    dom: () => import('./renderers/dom.js'),
    phaser: () => import('./renderers/phaser.js'),
    pixi: () => import('./renderers/pixi.js'),
};
type Renderer = keyof typeof adapters;
type Mode = 'board' | 'room';
type Input = { type: 'move'; from: number; to: number } | { type: 'generate' | 'order' | 'tick' };

declare global {
    interface Window {
        rendererSpike?: {
            renderer: Renderer;
            mode: Mode;
            backend: SceneView['backend'];
            workload: typeof workload;
            getSnapshot(): State;
            getRoomFrameCount(): number;
        };
    }
}

const root = createRoot(document.getElementById('spike')!);
let boardView: SceneView | undefined;
let animationRequest = 0;
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

function Header() {
    return <header>
        <h1>Чайный сад</h1>
        <p className="sub">Сравнение рендереров</p>
    </header>;
}

function Board({ session, interactive }: { session: Session; interactive: boolean }) {
    const snapshot = useSyncExternalStore(listener => session.subscribe(listener), () => session.snapshot);
    const gesture = useRef<{ from: number; id: number; revision: number; x: number; y: number } | null>(null);
    const [selected, setSelected] = useState<{ cell: number; revision: number } | null>(null);
    const [message, setMessage] = useState('');
    const [recovery, setRecovery] = useState(false);
    const [animatedCell, setAnimatedCell] = useState<number | null>(null);

    useEffect(() => {
        if (!interactive) return;
        startClock(session, reason => {
            setMessage(errors[reason]!);
            setRecovery(true);
        });
        const clearTransient = () => { gesture.current = null; setSelected(null); };
        document.addEventListener('visibilitychange', clearTransient);
        return () => {
            document.removeEventListener('visibilitychange', clearTransient);
            stopClock();
        };
    }, [interactive, session]);

    async function dispatch(input: Input, revision = session.snapshot.revision) {
        if (recovery) return;
        const result = await session.dispatch({ ...input, revision, now: Date.now() } as Command);
        if (!result.ok) {
            if (result.reason !== 'NO_CHANGE') setMessage(errors[result.reason] ?? 'Действие недоступно.');
            if (result.reason === 'SAVE') {
                setRecovery(true);
                stopClock();
            }
            return;
        }

        switch (result.effect) {
            case 'merge': {
                setMessage('Получен новый предмет!');
                if (input.type !== 'move' || reducedMotion.matches) return;
                const merge = { cell: input.to, started: performance.now() };
                cancelAnimationFrame(animationRequest);
                setAnimatedCell(input.to);
                function frame(now: number) {
                    boardView?.draw(boardSprites(session.snapshot, merge, now));
                    if (now - merge.started < 180) animationRequest = requestAnimationFrame(frame);
                    else setAnimatedCell(null);
                }
                frame(merge.started);
                break;
            }
            case 'order': setMessage(`Заказ выполнен. +${fixture.order.reward} монет`); break;
            case 'generate': setMessage(`Предмет создан. −${fixture.generator.cost} энергия`); break;
            case 'move': setMessage('Предмет перемещён.'); break;
        }
    }

    function choose(cell: number) {
        if (!selected) {
            if (session.snapshot.board[cell]) setSelected({ cell, revision: session.snapshot.revision });
            return;
        }
        setSelected(null);
        if (cell !== selected.cell) void dispatch({ type: 'move', from: selected.cell, to: cell }, selected.revision);
    }

    function pointerDown(event: PointerEvent<HTMLDivElement>) {
        if (event.button !== 0 || gesture.current || session.busy) return;
        const from = cellAt(event);
        if (from === null || (fixture.blocked as readonly number[]).includes(from)) return;
        gesture.current = { from, id: event.pointerId, revision: session.snapshot.revision, x: event.clientX, y: event.clientY };
        event.currentTarget.setPointerCapture(event.pointerId);
    }

    function pointerUp(event: PointerEvent<HTMLDivElement>) {
        const previous = gesture.current;
        if (previous?.id !== event.pointerId) return;
        gesture.current = null;
        const to = cellAt(event);
        if (to === null) {
            setSelected(null);
            return;
        }
        if (previous.revision !== session.snapshot.revision) {
            setSelected(null);
            setMessage(errors.STALE!);
            return;
        }
        if (previous.from !== to || Math.hypot(previous.x - event.clientX, previous.y - event.clientY) > 8) {
            setSelected(null);
            if (previous.from !== to) void dispatch({ type: 'move', from: previous.from, to }, previous.revision);
        } else {
            choose(to);
        }
    }

    function clearGesture(event: PointerEvent<HTMLDivElement>) {
        if (gesture.current?.id !== event.pointerId) return;
        gesture.current = null;
        setSelected(null);
    }

    function keyboardClick(event: MouseEvent<HTMLDivElement>) {
        if (event.detail !== 0 || !(event.target instanceof HTMLElement)) return;
        const button = event.target.closest<HTMLElement>('[data-cell]');
        if (button) choose(Number(button.dataset.cell));
    }

    const orderReady = Boolean(ready(snapshot, fixture));

    return <>
        <Header />
        <div id="app" inert={!interactive} aria-busy={!interactive} onKeyDown={event => {
            if (event.key === 'Escape') {
                gesture.current = null;
                setSelected(null);
            }
        }}>
            <div className="hud">
                <div><span>Энергия</span><strong id="energy">{snapshot.energy}</strong></div>
                <div><span>Монеты</span><strong id="coins">{snapshot.coins}</strong></div>
            </div>
            <section className="order-panel">
                <div><h2>Чашка чая</h2><p id="order-state">{snapshot.orderDone ? 'Выполнен' : orderReady ? 'Готов к выдаче' : 'Нужна чашка чая'}</p></div>
                <button id="order" disabled={recovery || snapshot.orderDone || !orderReady} onClick={() => void dispatch({ type: 'order' })}>Выдать · +{fixture.order.reward}</button>
            </section>
            <div className="board-wrap">
                <div className="spike-stage">
                    <div id="board" aria-label="Игровое поле" inert={recovery} onPointerDown={pointerDown}
                        onPointerUp={pointerUp} onPointerCancel={clearGesture} onLostPointerCapture={clearGesture} onClick={keyboardClick}>
                        {snapshot.board.map((item, index) => {
                            const blocked = (fixture.blocked as readonly number[]).includes(index);
                            const title = item ? fixture.items[item.kind as keyof typeof fixture.items].title : blocked ? 'Закрыто' : 'Пусто';
                            return <button key={index} type="button" className={selected?.cell === index ? 'cell selected' : 'cell'}
                                data-cell={index} data-animating={animatedCell === index ? 'true' : undefined}
                                disabled={blocked} aria-label={`${index + 1}: ${title}`}>
                                {item ? <span>{title}</span> : blocked ? '×' : null}
                            </button>;
                        })}
                    </div>
                    <div className="spike-layer" aria-hidden="true" />
                </div>
            </div>
            <button id="generate" className="primary" disabled={recovery || snapshot.energy < fixture.generator.cost}
                onClick={() => void dispatch({ type: 'generate' })}>Собрать чай · −{fixture.generator.cost} энергия</button>
            <p className="hint">Перетащите одинаковые предметы друг на друга или выберите две клетки.</p>
        </div>
        <p id="message" role="status">{message}</p>
    </>;
}

function cellAt(event: PointerEvent<HTMLDivElement>) {
    const button = document.elementFromPoint(event.clientX, event.clientY)?.closest<HTMLButtonElement>('[data-cell]');
    return button && event.currentTarget.contains(button) ? Number(button.dataset.cell) : null;
}

let stopClock = () => {};
function startClock(session: Session, onSaveFailure: (reason: 'SAVE') => void) {
    let timer: number | undefined;
    let active = true;
    const schedule = () => {
        clearTimeout(timer);
        const deadline = session.snapshot.deadline;
        if (active && deadline !== null) timer = window.setTimeout(tick, Math.min(2147483647, Math.max(100, deadline - Date.now())));
    };
    async function tick() {
        if (!active) return;
        const result = await session.dispatch({ type: 'tick', revision: session.snapshot.revision, now: Date.now() });
        if (!result.ok && result.reason === 'SAVE') {
            stopClock();
            onSaveFailure(result.reason);
        } else if (!result.ok) schedule();
    }
    const resume = () => { if (!document.hidden) void tick(); };
    const unsubscribe = session.subscribe(schedule);
    document.addEventListener('visibilitychange', resume);
    stopClock = () => {
        active = false;
        clearTimeout(timer);
        unsubscribe();
        document.removeEventListener('visibilitychange', resume);
    };
    void tick();
}

async function boot() {
    const query = new URLSearchParams(location.search);
    const requested = query.get('renderer') ?? 'dom';
    if (!Object.hasOwn(adapters, requested)) throw Error(`Неизвестный рендерер: ${requested}`);
    const renderer = requested as Renderer;
    const mode: Mode = query.get('mode') === 'room' ? 'room' : 'board';
    const { mount } = await adapters[renderer]();
    const saves = await openSave(fixture);
    const session = new Session(await saves.loadOrCreate(initial(fixture, Date.now())), fixture, saves);
    let roomFrames = 0;
    let frame = 0;
    let unsubscribe: (() => void) | undefined;

    flushSync(() => root.render(mode === 'room' ? <>
        <Header />
        <div className="board-wrap spike-room-stage">
            <div className="spike-room" aria-label="Синтетическая сцена чайной" role="img" />
        </div>
    </> : <Board session={session} interactive={false} />));

    const layer = document.querySelector<HTMLElement>(mode === 'room' ? '.spike-room' : '.spike-layer')!;
    const view = await mount(layer);

    if (mode === 'room') {
        const start = performance.now();
        function draw(now: number) {
            animateRoom(now - start, view.draw);
            roomFrames++;
            frame = requestAnimationFrame(draw);
        }
        draw(start);
    } else {
        const draw = () => view.draw(boardSprites(session.snapshot, null, performance.now()));
        boardView = view;
        unsubscribe = session.subscribe(draw);
        draw();
        flushSync(() => root.render(<Board session={session} interactive />));
    }

    window.rendererSpike = {
        renderer, mode, backend: view.backend, workload,
        getSnapshot: () => session.snapshot,
        getRoomFrameCount: () => roomFrames,
    };
    function dispose(event: PageTransitionEvent) {
        if (event.persisted) return;
        stopClock();
        unsubscribe?.();
        cancelAnimationFrame(frame);
        cancelAnimationFrame(animationRequest);
        view.destroy();
        root.unmount();
        window.removeEventListener('pagehide', dispose);
    }
    window.addEventListener('pagehide', dispose);
}

void boot().catch((error: unknown) => {
    console.error(error);
    root.render(<><Header /><p id="message" role="alert">Не удалось загрузить тестовую сцену или сохранение.</p></>);
});
