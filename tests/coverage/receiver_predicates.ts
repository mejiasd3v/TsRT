interface FixtureReadonlyArray<T> {
    readonly length: number;
    readonly [n: number]: T;
    every<S extends T>(predicate: (value: T, index: number, array: readonly T[]) => value is S, thisArg?: any): this is readonly S[];
    every(predicate: (value: T, index: number, array: readonly T[]) => unknown, thisArg?: any): boolean;
}
function isText(value: string | number): value is string {
    return typeof value === "string";
}
function accepts(value: string | number): boolean {
    return typeof value === "string";
}
declare const sequence: FixtureReadonlyArray<string | number>;
const checked: boolean = sequence.every(isText);
if (sequence.every(isText)) {
    const text: string = sequence[0];
    const array: readonly string[] = sequence;
} else {
    const union: string | number = sequence[0];
}
if (sequence.every(accepts)) {
    const item: string | number = sequence[0];
}
if (sequence.every<string>(isText, {})) {
    const explicit: string = sequence[0];
}

class Receiver {
    ready(): this is { value: number } {
        return true;
    }

    read(): number {
        if (this.ready()) {
            return this.value;
        }
        return 0;
    }
}
const receiver = new Receiver();
if (receiver.ready()) {
    const value: number = receiver.value;
}

interface General {
    narrow(): this is Specific;
    name: string;
}
interface Specific extends General {
    value: number;
}
declare const current: General;
if (current.narrow()) {
    const yes: number = current.value;
}
declare const collection: { entry: General };
if (collection.entry.narrow()) {
    const yes: number = collection.entry.value;
}
interface Left {
    narrow(): this is Left;
    live: true;
    value: number;
}
interface Right {
    narrow(): this is Left;
    live: false;
    message: string;
}
declare const either: Left | Right;
if (either.narrow()) {
    const yes: number = either.value;
} else {
    const no: string = either.message;
}
