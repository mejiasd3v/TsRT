interface Receiver<T> { value: T; }
function replace<T>(this: Receiver<T>, next: T): T {
    const previous: T = this.value;
    this.value = next;
    return previous;
}
const numeric: (this: Receiver<number>, next: number) => number = replace;
const text: (next: string) => string = replace;
const numberBox: Receiver<number> & { change: typeof numeric } = { value: 1, change: numeric };
const first: number = numberBox.change(2);
const secondBox = { value: "old", change: replace };
const second: string = secondBox.change("new");
function render(this: Receiver<number>): () => number {
    return () => this.value;
}
const renderer = { value: 2, render };
const callback = renderer.render();
const result: number = callback();

function ignoreReceiver(this: void, value: number): number {
    return value;
}
const ordinary: number = ignoreReceiver(1);
