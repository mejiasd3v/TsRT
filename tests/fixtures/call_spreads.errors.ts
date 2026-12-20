declare function fixed(a: number, b: string): string;
declare function addRest(head: number, ...tail: string[]): string;
declare function rest(...tail: string[]): string;
declare function first<T>(...values: T[]): T;
declare const wrongPair: [number, number];
declare const extra: [number, string, boolean];
declare const short: [number];
declare const empty: [];
declare const strings: string[];
declare const numbers: number[];
declare const unknownInput: unknown;
fixed(...wrongPair);
fixed(...extra);
fixed(...short);
fixed(...empty);
fixed(...strings);
fixed(1, ...strings);
fixed(...unknownInput);
addRest(...strings);
addRest(1, ...numbers);
rest(...unknownInput);
const inferred: string = first(...numbers);
const supplied: string = first<string>(...numbers);
interface SpreadParent {
    run(this: { ready: boolean }, ...values: string[]): string;
}
interface SpreadChild extends SpreadParent {
    ready: boolean;
}
declare const inherited: SpreadChild;
const detached = inherited.run;
detached(...strings);
detached(...unknownInput);
const wrongResult: number = fixed(...strings);
declare function takeCallback(cb: (a: number) => string, code: number): string;
takeCallback((value: string) => value, ...short);
takeCallback(value => value, ...short);
