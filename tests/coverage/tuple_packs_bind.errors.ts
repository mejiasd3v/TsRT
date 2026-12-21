interface BindContext { token: string; }
interface OriginalBind {
    (this: BindContext, first: number, second: string, last: boolean): number;
    bind<T, A extends any[], B extends any[], R>(this: (this: T, ...args: [...A, ...B]) => R, thisArg: T, ...args: A): (...args: B) => R;
}
declare const target: OriginalBind;
const badPrefix = target.bind({ token: "ready" }, "wrong");
const badContext = target.bind({ token: false }, 1);
const badExtra = target.bind({ token: "ready" }, 1, "value", true, false);
const remainder = target.bind({ token: "ready" }, 1);
const badType: number = remainder("value", 1);
const badCount: number = remainder("value");
const badResult: string = remainder("value", true);
