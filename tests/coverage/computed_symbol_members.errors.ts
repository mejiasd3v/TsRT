declare const iterator: unique symbol;
declare const marker: unique symbol;
declare const mismatch: unique symbol;

interface IterableLike<T> {
    [iterator](): IterableLike<T>;
    value: T;
}
interface Derived<T> extends IterableLike<T> {
    [iterator](): Derived<T>;
    "iterator"(): boolean;
    readonly [marker]: number;
}
interface Wrong<T> extends IterableLike<T> {
    [iterator](): Wrong<number>;
    value: T;
}

declare const source: Derived<string>;
const wrong: string = source[marker];
source[iterator]("extra");
source[mismatch];
source[marker] = 1;
const wrongKey: keyof Derived<string> = mismatch;
declare const stringOnly: { iterator(): boolean };
const needsSymbol: { [iterator](): IterableLike<string> } = stringOnly;
