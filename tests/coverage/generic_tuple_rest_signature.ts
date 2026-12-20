interface PackContext { token: string; }
type LocalHandler<A extends any[], R> = (this: PackContext, ...args: A) => R;
type DirectHandler<A extends any[], R> = (...args: A) => R;
type Alias<A extends any[]> = DirectHandler<A, string>;
declare const handler: LocalHandler<[number, string], boolean>;
declare const direct: Alias<[boolean, string]>;
declare const empty: DirectHandler<[], number>;
declare const array: DirectHandler<number[], string>;
const owner = { token: "ready", handler };
const withReceiver: boolean = owner.handler(1, "value");
const withArguments: string = direct(true, "value");
const withoutArguments: number = empty();
const withOpenArray: string = array(1, 2, 3);

interface ApplyContext { token: string; }
interface OriginalApply {
    (this: ApplyContext, value: number, label: string): boolean;
    apply<T, A extends any[], R>(this: (this: T, ...args: A) => R, thisArg: T, args: A): R;
}
declare const target: OriginalApply;
const pair: [number, string] = [1, "value"];
const literal: boolean = target.apply({ token: "ready" }, [1, "value"]);
const explicit: boolean = target.apply<ApplyContext, [number, string], boolean>({ token: "ready" }, pair);
const inferred: boolean = target.apply({ token: "ready" }, pair);
