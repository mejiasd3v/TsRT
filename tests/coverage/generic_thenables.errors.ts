interface LocalPromiseLike<T> {
    then<TResult1 = T, TResult2 = never>(onfulfilled?: ((value: T) => TResult1 | LocalPromiseLike<TResult1>) | undefined | null, onrejected?: ((reason: any) => TResult2 | LocalPromiseLike<TResult2>) | undefined | null): LocalPromiseLike<TResult1 | TResult2>;
}
type LocalAwaited<T> = T extends null | undefined ? T :
    T extends object & { then(onfulfilled: infer F, ...args: infer _): any } ?
        F extends ((value: infer V, ...args: infer _) => any) ? LocalAwaited<V> : never :
    T;

declare const promise: LocalPromiseLike<number>;
const wrongChain: LocalPromiseLike<string> = promise.then(value => value);
promise.then((value: string) => value);
promise.then(value => value === "text");
declare const awaited: LocalAwaited<LocalPromiseLike<LocalPromiseLike<number>>>;
const wrongValue: string = awaited;

interface CycleThenable {
    then<R>(resolve: (value: CycleThenable) => R): R;
}
type Infinite = LocalAwaited<CycleThenable>;
