interface SymbolConstructor { (description?: string | number): symbol; }
declare var Symbol: SymbolConstructor;
interface SymbolConstructor { readonly iterator: unique symbol; readonly toStringTag: unique symbol; }
declare const one: unique symbol;
declare const two: unique symbol;
declare let writable: unique symbol;
type InvalidPosition = unique symbol;
interface WritableProperty { key: unique symbol; }
interface Fields { readonly a: unique symbol; readonly b: unique symbol; }
declare const owner: Fields;
const different: typeof one = two;
const differentField: typeof owner.a = owner.b;
const differentWellKnown: typeof Symbol.iterator = Symbol.toStringTag;
const alias = one;
const widened: typeof one = alias;
const equality: boolean = one === two;
type MissingProperty = typeof owner.missing;
declare function ordinary(): symbol;
const invalidInitializer: unique symbol = ordinary();
const correctInitializer: unique symbol = Symbol();
const sampled = Symbol();
const differentInferred: typeof one = sampled;
