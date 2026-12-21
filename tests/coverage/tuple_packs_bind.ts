interface BindContext { token: string; }
interface OriginalBind {
    (this: BindContext, first: number, second: string, last: boolean): number;
    bind<T, A extends any[], B extends any[], R>(this: (this: T, ...args: [...A, ...B]) => R, thisArg: T, ...args: A): (...args: B) => R;
}
declare const target: OriginalBind;
const remainder = target.bind({ token: "ready" }, 1);
const result: number = remainder("value", true);
const all = target.bind({ token: "ready" });
const allResult: number = all(1, "value", true);
const none = target.bind({ token: "ready" }, 1, "value", true);
const noneResult: number = none();
const args: [number, string] = [1, "value"];
declare const ready: BindContext;
const spreadRemainder = target.bind(ready, ...args);
const spreadResult: number = spreadRemainder(true);
