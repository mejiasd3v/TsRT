interface Scope { label: string }
declare const key: unique symbol;

interface Callable<T> {
    (this: Scope, value: unknown): value is Scope;
    <R extends T>(this: Scope, value: R): R;
    readonly [key]: T;
    [Symbol.iterator](): T;
    [name: string]: unknown;
}

declare function isNumber(this: void, value: unknown): value is number;
type HasThis = { matches(value: unknown): this is Scope };
type TypeOps<T> = keyof T[] | readonly T[] & { length: number };
type Receiver<T> = (this: Scope, value: T) => value is T;
