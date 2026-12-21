interface LocalPromiseLike<T> {
    then<TResult1 = T, TResult2 = never>(onfulfilled?: ((value: T) => TResult1 | LocalPromiseLike<TResult1>) | undefined | null, onrejected?: ((reason: any) => TResult2 | LocalPromiseLike<TResult2>) | undefined | null): LocalPromiseLike<TResult1 | TResult2>;
}
type LocalAwaited<T> = T extends null | undefined ? T :
    T extends object & { then(onfulfilled: infer F, ...args: infer _): any } ?
        F extends ((value: infer V, ...args: infer _) => any) ? LocalAwaited<V> : never :
    T;

declare const promise: LocalPromiseLike<number>;
const chained: LocalPromiseLike<string> = promise.then(value => value > 0 ? "positive" : "other");
const repeated: LocalPromiseLike<number> = chained.then(value => value === "positive" ? 1 : 0);
const flattened: LocalPromiseLike<number> = promise.then(() => promise);
const unchanged: LocalPromiseLike<number> = promise.then(null);
const empty: LocalPromiseLike<number> = promise.then();
const mixed: LocalPromiseLike<number | string> = promise.then<number | string>(value => value > 0 ? promise : "missing");
declare const awaited: LocalAwaited<LocalPromiseLike<LocalPromiseLike<string>>>;
const text: string = awaited;
