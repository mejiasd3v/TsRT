type LocalAwaited<T> = T extends null | undefined ? T : // special case for `null | undefined` when not in `--strictNullChecks` mode
    T extends object & { then(onfulfilled: infer F, ...args: infer _): any; } ? // `await` only unwraps object types with a callable `then`. Non-object types are not unwrapped
        F extends ((value: infer V, ...args: infer _) => any) ? // if the argument to `then` is callable, extracts the first argument
            LocalAwaited<V> : // recursively unwrap the value
        never : // the argument to `then` was not callable
    T; // non-object or non-thenable


interface Thenable<Value> {
    then(settle: (value: Value) => void, marker: number): void;
}
interface NotThenable {
    then: string;
}
interface BadThenable {
    then(settle: number): void;
}
declare const plain: LocalAwaited<number>;
const plainNumber: number = plain;
declare const nested: LocalAwaited<Thenable<Thenable<string>>>;
const nestedText: string = nested;
declare const union: LocalAwaited<Thenable<number> | "text" | null | undefined>;
const unionValue: number | "text" | null | undefined = union;
declare const retained: LocalAwaited<NotThenable>;
const retainedValue: NotThenable = retained;
declare const bad: LocalAwaited<BadThenable>;
const bottom: never = bad;
declare const noValue: LocalAwaited<never>;
const noValueExpected: never = noValue;
declare const noType: LocalAwaited<unknown>;
const noTypeExpected: unknown = noType;
declare const nullValue: LocalAwaited<null>;
const stillNull: null = nullValue;
declare const unspecified: LocalAwaited<any>;
const anyExpected: string = unspecified;
interface OptionalThenable {
    then(settle?: ((value: string, context?: boolean) => void) | null, reject?: boolean): void;
}
interface OpenThenable {
    then(settle: (value: number, ...metadata: string[]) => void, ...failures: unknown[]): unknown;
}
interface RequiredAndOpenThenable {
    then(settle: (value: boolean, required: number, ...metadata: string[]) => void, id: number, ...failures: unknown[]): unknown;
}
declare const optional: LocalAwaited<OptionalThenable>;
const optionalText: string = optional;
declare const openResult: LocalAwaited<OpenThenable>;
const openValue: number = openResult;
declare const combined: LocalAwaited<RequiredAndOpenThenable>;
const combinedValue: boolean = combined;

type TailOf<T> = T extends (first: infer V, ...args: infer Tail) => any ? Tail : never;
declare const tail: TailOf<(first: string, last: boolean) => void>;
const actualTail: [boolean] = tail;
