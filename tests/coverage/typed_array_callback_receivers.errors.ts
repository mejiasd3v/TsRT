interface Sequence<T> {
    current: T;
    every(predicate: (value: T, index: number, container: this) => boolean): boolean;
}
interface Specialized extends Sequence<number> { label: string; }
declare const sequence: Specialized;
sequence.every((value, index, container) => {
    const wrong: number = container.label;
    const wrongValue: string = value;
    const missing = container.missing;
    return index > 0;
});
interface Unrelated extends Sequence<number> { absent: boolean; }
sequence.every((value: number, index: number, container: Unrelated) => true);
