declare const iterator: unique symbol;
declare const marker: unique symbol;

interface IterableLike<T> {
    [iterator](): IterableLike<T>;
    value: T;
}
interface Derived<T> extends IterableLike<T> {
    [iterator](): Derived<T>;
    "iterator"(): boolean;
    readonly [marker]: number;
}

declare const source: Derived<string>;
const next: Derived<string> = source[iterator]();
const inherited: IterableLike<string> = next;
const text: string = inherited[iterator]().value;
const visible: boolean = next.iterator();
const value: number = next[marker];
const key: keyof Derived<string> = iterator;
const stringKey: keyof Derived<string> = "iterator";
type Member = Derived<string>[typeof iterator];
declare const detached: Member;
const recovered: string = detached().value;

function shadow(Keys: { readonly iterator: typeof marker }): number {
    type Local = { readonly [Keys.iterator]: number };
    const accepted: Local = source;
    return accepted[Keys.iterator];
}
