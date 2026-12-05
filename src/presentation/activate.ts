// Some mobile browsers omit click on the first tap following a captured board drag.
// Handle a primary, stationary touch release on this control and consume its
// compatibility click. Mouse, keyboard and assistive activation retain native click.
export function activateOrder(button: HTMLButtonElement, submit: () => void) {
    let press: { id: number; x: number; y: number } | null = null;
    let handledAt = -Infinity;
    button.addEventListener('pointerdown', event => {
        if (event.pointerType === 'touch' && event.isPrimary && !button.disabled)
            press = { id: event.pointerId, x: event.clientX, y: event.clientY };
    });
    button.addEventListener('pointercancel', event => {
        if (press?.id === event.pointerId) press = null;
    });
    button.addEventListener('pointerup', event => {
        if (press?.id !== event.pointerId) return;
        const start = press;
        press = null;
        if (Math.hypot(event.clientX - start.x, event.clientY - start.y) > 8 ||
            !button.contains(document.elementFromPoint(event.clientX, event.clientY)) || button.disabled) return;
        handledAt = event.timeStamp;
        submit();
    });
    button.addEventListener('click', event => {
        if (event.detail > 1 || (event.detail > 0 && event.timeStamp - handledAt < 700 &&
            (!('pointerType' in event) || event.pointerType === 'touch'))) return;
        submit();
    });
}
