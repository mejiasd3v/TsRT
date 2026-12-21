interface SymbolConstructor {
    (description?: string | number): symbol;
    for(key: string): symbol;
}
declare var Symbol: SymbolConstructor;
interface SymbolConstructor { readonly iterator: unique symbol; }
declare const one: unique symbol;
declare const forward: typeof later;
declare const later: (unique symbol);
const stableForward: typeof later = forward;
const primitive: symbol = one;
const preserved: typeof one = one;
const wellKnown: typeof Symbol.iterator = Symbol.iterator;
const constructorCall: unique symbol = Symbol("name");
const registryCall: unique symbol = Symbol.for("name");
const inferred = Symbol("inferred");
const sameInferred: typeof inferred = inferred;
interface Merged { readonly key: unique symbol; }
interface Merged { readonly key: unique symbol; }
interface Holder<T> { readonly key: unique symbol; value: T; }
declare const numbers: Holder<number>;
declare const words: Holder<string>;
declare const merged: Merged;
const sameMerged: typeof merged.key = merged.key;
const sameGeneric: typeof numbers.key = words.key;
let uninitialized: Merged;
type DeclaredKey = typeof uninitialized.key;
const fromDeclaredType: DeclaredKey = merged.key;
class Counter { value: number; constructor(count: number) { this.value = count; } }
const constructor: typeof Counter = Counter;
const count: number = new constructor(3).value;
