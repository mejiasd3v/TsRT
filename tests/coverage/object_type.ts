interface ObjectConstructor { create(o: object | null): any; }
declare var Object: ObjectConstructor;
function keepObject<T extends object>(value: T): T { return value; }
const source = { count: 1 };
const value: object = source;
declare const boxedValue: Number;
const boxed: object = boxedValue;
const callable: object = () => true;
const array: object = [1];
const empty: object = {};
declare const bottom: never;
const bottomObject: object = bottom;
const text: string = value.toString();
const fromNull = Object.create(null);
const fromObject = Object.create(value);
fromNull.__ = undefined;
delete fromNull.__;
const tracked = keepObject(source);
const count: number = tracked.count;
type FiniteRecord<K extends keyof any, V> = { [P in K]: V };
const noKeys: FiniteRecord<keyof object, number> = {};
type ThenCheck<T> = T extends object & { then(value: number): void } ? "thenable" : "plain";
const matching: ThenCheck<{ then(value: number): void }> = "thenable";
const plain: ThenCheck<number> = "plain";
declare const directFunction: object & (() => number);
const result: number = directFunction();
const arrayIntersection: object & number[] = [1, 2];
const first: number = arrayIntersection[0];
function renderObject(value: object | number): string {
    if (typeof value === "object") {
        return value.toString();
    }
    return value.toString();
}
