interface Sequence<T> {
    current: T;
    every(predicate: (value: T, index: number, container: this) => boolean): boolean;
    find(predicate: (value: T, index: number, container: this) => boolean): T | undefined;
    find(predicate: (value: T) => boolean, from: number): T | undefined;
    transform<U>(callback: (value: T, container: this) => U): U;
    update(callback: (container: this) => void): this;
}
interface Specialized extends Sequence<number> { label: string; }
declare const sequence: Specialized;
const ok: boolean = sequence.every((value, index, container) => {
    const label: string = container.label;
    const same: number = container.current;
    return value > index;
});
const result: number | undefined = sequence.find((value, index, container) => container.label.length > index);
const inferred: string = sequence.transform((value, container) => container.label);
const retained: Specialized = sequence.update(container => { const name: string = container.label; });
const extracted = sequence.every;
const bound: boolean = extracted((value, index, container) => container.current === value);
