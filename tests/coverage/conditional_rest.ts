type LocalReceiver<T> = T extends (this: infer U, ...args: never) => any ? U : unknown;
type LocalOmit<T> = unknown extends LocalReceiver<T> ? T : T extends (...args: infer A) => infer R ? (...args: A) => R : T;
type LocalParameters<T extends (...args: any) => any> = T extends (...args: infer P) => any ? P : never;

declare const detached: LocalOmit<(this: { owner: string }, value: number, label: string) => boolean>;
const result: boolean = detached(1, "item");
declare const zero: LocalOmit<(this: void) => number>;
const fixedZero: number = zero();
declare const identity: LocalOmit<(value?: string) => number>;
const optionalPreserved: number = identity();
declare const identityRest: LocalOmit<(...args: number[]) => string>;
const openRestPreserved: string = identityRest(1, 2, 3);
const fixed: LocalParameters<(value: number, label: string) => string> = [2, "fixed"];
const empty: LocalParameters<() => string> = [];
const unconstrained: LocalParameters<any> = [2, "any"];
