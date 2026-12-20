interface Entry {
    label: string;
}
interface Factory {
    new (label: string, rest?: string): Entry;
    (): number;
    (selector: string): string;
    readonly key: number;
}
declare const factory: Factory;
const badNewType = new factory(3);
const badNewCount = new factory();
const badCallType = factory(false);
const badCallCount = factory("x", "y");
const badReturn: number = factory("x");
const wrongKey: string = factory.key;
const badInstance: number = new factory("x").label;
type Constructor = new (label: string) => Entry;
const noSignature: Constructor = {};
const fromFunction: Constructor = (label: string) => ({label});
interface Callable {
    (label: string): Entry;
}
declare const callable: Callable;
const pureConstructor: Constructor = factory;
const wrongSide = pureConstructor("x");
const wrongNewSide = new callable("x");
interface Constrained {
    new <T extends string>(label: T): T;
}
declare const constrained: Constrained;
const wrongGeneric = new constrained<number>(1);
