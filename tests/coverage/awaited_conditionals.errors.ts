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
interface SelfThenable {
    then(resolve: (value: SelfThenable) => void): void;
}
declare const nested: LocalAwaited<Thenable<Thenable<string>>>;
const wrongNested: number = nested;
declare const union: LocalAwaited<Thenable<number> | "text" | null | undefined>;
const wrongUnion: number = union;
declare const retained: LocalAwaited<NotThenable>;
const wrongThen: string = retained;
type Infinite = LocalAwaited<SelfThenable>;
