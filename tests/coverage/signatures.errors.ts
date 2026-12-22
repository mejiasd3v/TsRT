interface Entry {
    label: string;
}
interface Factory {
    new (label: string, rest?: string): Entry;
    (): number;
    (selector: string): string;
    readonly key: number;
}
declare const factory: Factory;
const badNewType = new factory(3);
const badNewCount = new factory();
const badCallType = factory(false);
const badCallCount = factory("x", "y");
const badReturn: number = factory("x");
const wrongKey: string = factory.key;
const badInstance: number = new factory("x").label;
type Constructor = new (label: string) => Entry;
const noSignature: Constructor = {};
const fromFunction: Constructor = (label: string) => ({label});
interface Callable {
    (label: string): Entry;
}
declare const callable: Callable;
const pureConstructor: Constructor = factory;
const wrongSide = pureConstructor("x");
const wrongNewSide = new callable("x");
interface Constrained {
    new <T extends string>(label: T): T;
}
declare const constrained: Constrained;
const wrongGeneric = new constrained<number>(1);

declare enum Kind { One, Two }
interface Item { kind: Kind; }
interface Token<K extends Kind> extends Item { kind: K; pos: number; }
declare function tokenFactory(): new <K extends Kind>(kind: K, start?: number) => Token<K>;
let Build: new (kind: Kind, start: number) => Item;
function create(k: Kind) {
    return new (Build || (Build = tokenFactory()))(k, 0);
}
const item: Item = create(Kind.One);
const tooSpecific: Token<Kind> = create(Kind.Two);
const badKind: new (kind: string) => Item = tokenFactory();
const badResult: new (kind: Kind) => Entry = tokenFactory();
declare const specific: new <T extends Token<Kind>>(kind: number) => T;
const general: new (kind: number) => Item = specific;
const unrelated: new (kind: number) => Entry = specific;

interface Handler<T> { handle: (item: T) => void; }
declare const withCallback: new <T>(callback: (item: T) => void, value: T) => Handler<T>;
const conflict: new (callback: (item: Item) => void, value: Token<Kind>) => Handler<Item> = withCallback;
const literalConflict: new (callback: (item: number) => void, value: 1) => Handler<number> = withCallback;

interface Pair<T> { first: T; second: T; }
declare const pair: new <T>() => Pair<T>;
const resultConflict: new () => { first: Token<Kind>; second: Item } = pair;
declare const fixedPair: new <T, U>(value: T) => { a: T; b: T; c: U };
const fixed: new (value: Token<Kind>) => { a: Token<Kind>; b: Item; c: number } = fixedPair;
