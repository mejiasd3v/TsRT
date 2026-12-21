interface LocalObjectConstructor { create(o: object | null): any; }
declare const creator: LocalObjectConstructor;
function keepObject<T extends object>(value: T): T { return value; }
const numberValue: object = 1;
const text: object = "value";
const truth: object = true;
const nil: object = null;
const missing: object = undefined;
declare const emptyResult: void;
const voidValue: object = emptyResult;
const unavailable: keyof object = "some-key";
const wrongArgument = keepObject("value");
const wrongPrototype = creator.create(1);
const missingPrototype = creator.create(undefined);
declare const value: object;
const unknownMember = value.count;
const notCallable: () => number = value;
const notPrimitive: string = value;
const intersectionNull: object & null = null;
const intersectionUndefined: object & undefined = undefined;
const intersectionVoid: object & void = undefined;
const structural: object & { length: number } = "text";
const comparison: boolean = value === 1;
function compareObject(value: object | number): void {
    if (typeof value !== "object") {
        const stillObject: object = value;
    }
}
