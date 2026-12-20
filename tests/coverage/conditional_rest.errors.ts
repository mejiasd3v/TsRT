type LocalReceiver<T> = T extends (this: infer U, ...args: never) => any ? U : unknown;
type LocalOmit<T> = unknown extends LocalReceiver<T> ? T : T extends (...args: infer A) => infer R ? (...args: A) => R : T;
type LocalParameters<T extends (...args: any) => any> = T extends (...args: infer P) => any ? P : never;

declare const detached: LocalOmit<(this: { owner: string }, value: number, label: string) => boolean>;
const missing: boolean = detached(1);
const wrongArgument: boolean = detached("wrong", "label");
const wrongResult: string = detached(1, "label");
const excess: boolean = detached(1, "label", true);
declare const zero: LocalOmit<(this: void) => number>;
const badZero: number = zero(1);
declare const identity: LocalOmit<(value?: string) => number>;
const badOptional: number = identity(2);
const wrongTuple: LocalParameters<(value: number, label: string) => string> = ["wrong", 2];
const wrongEmpty: LocalParameters<() => string> = [1];
const unreachable: LocalParameters<never> = [];
