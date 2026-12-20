interface PackContext { token: string; }
type LocalHandler<A extends any[], R> = (this: PackContext, ...args: A) => R;
type DirectHandler<A extends any[], R> = (...args: A) => R;
declare const handler: LocalHandler<[number, string], boolean>;
declare const empty: DirectHandler<[], number>;
declare const array: DirectHandler<number[], string>;
const owner = { token: "ready", handler };
const wrongArgument: boolean = owner.handler(1, 2);
const wrongCount: boolean = owner.handler(1);
const wrongResult: string = owner.handler(1, "value");
const wrongReceiver: boolean = handler(1, "value");
const wrongEmpty: number = empty(1);
const wrongArray: string = array(1, "two");

interface ApplyContext { token: string; }
interface OriginalApply {
    (this: ApplyContext, value: number, label: string): boolean;
    apply<T, A extends any[], R>(this: (this: T, ...args: A) => R, thisArg: T, args: A): R;
}
declare const target: OriginalApply;
const pair: [number, string] = [1, "value"];
const wrongTuple: [number, number] = [1, 3];
const invalid: boolean = target.apply({ token: "ready" }, wrongTuple);
const wrongAppliedResult: string = target.apply({ token: "ready" }, pair);
const invalidInline: boolean = target.apply({ token: "ready" }, [1, 3]);
