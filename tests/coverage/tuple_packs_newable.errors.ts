interface Constructed { value: number; }
interface OriginalConstructor {
    new (first: number, second: string, last: boolean): Constructed;
    bind<A extends any[], B extends any[], R>(this: new (...args: [...A, ...B]) => R, thisArg: any, ...args: A): new (...args: B) => R;
}
declare const Target: OriginalConstructor;
const BadPrefix = Target.bind(null, "wrong");
const Bound = Target.bind(null, 1);
const wrongType: Constructed = new Bound("value", 1);
const wrongCount: Constructed = new Bound("value");
const callable = Bound("value", true);
const wrongResult: string = new Bound("value", true);
