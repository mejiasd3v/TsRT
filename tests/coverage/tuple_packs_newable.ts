interface Constructed { value: number; }
interface OriginalConstructor {
    new (first: number, second: string, last: boolean): Constructed;
    bind<A extends any[], B extends any[], R>(this: new (...args: [...A, ...B]) => R, thisArg: any, ...args: A): new (...args: B) => R;
}
declare const Target: OriginalConstructor;
const Bound = Target.bind(null, 1);
const item: Constructed = new Bound("value", true);
const Empty = Target.bind(null, 1, "value", true);
const empty: Constructed = new Empty();
const Explicit = Target.bind<[number, string], [boolean], Constructed>(null, 1, "value");
const explicit: Constructed = new Explicit(true);
