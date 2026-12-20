interface Entry {
    label: string;
}
interface EntryFactory {
    new (label: string, ...remaining: string[]): Entry;
    (): string;
    (prefix: string): string;
    readonly prefix: string;
}
declare const factory: EntryFactory;
const original: string = factory.prefix;
const root: string = factory();
const formatted: string = factory("value");
const entry: Entry = new factory("a", "b");
const label: string = entry.label;

type Maker = new (label: string) => Entry;
class ConcreteEntry {
    label: string;
    constructor(value: string) {
        this.label = value;
    }
}
const makeEntry: Maker = ConcreteEntry;
const box: Entry = new makeEntry("label");
declare const shaped: { new (label: string): Entry; count: number };
const named: Entry = new shaped("x");
const count: number = shaped.count;

interface Transform<T> {
    (value: T): T;
}
const stringify: Transform<string> = value => value;
const text: string = stringify("text");
const direct: (value: string) => string = stringify;
const directText: string = direct("direct");

interface GenericConstructor {
    new <T extends string = string>(value?: T): { value: T };
}
declare const genericCtor: GenericConstructor;
const inferred = new genericCtor("inferred");
const explicit = new genericCtor<"explicit">("explicit");
const defaulted = new genericCtor();
const explicitValue: "explicit" = explicit.value;
const inferredValue: "inferred" = inferred.value;
const defaultedValue: string = defaulted.value;

interface Receiver<T> {
    new (value: T): { value: T };
}
interface Extended extends Transform<number> {
    readonly label: string;
}
declare const receiver: Receiver<number>;
declare const extended: Extended;
const numeric: number = new receiver(7).value;
const extendedNumeric: number = extended(4);
const extendedName: string = extended.label;

function make<T>(ctor: new (label: string) => T, label: string): T {
    return new ctor(label);
}
function use<T>(action: { (value: string): T }, value: string): T {
    return action(value);
}
const made: Entry = make(ConcreteEntry, "value");
const used: number = use((value: string): number => value.length, "length");
