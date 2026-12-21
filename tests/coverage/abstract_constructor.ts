type LocalConstructorParameters<T extends abstract new (...args: any) => any> = T extends abstract new (...args: infer P) => any ? P : never;
type LocalInstanceType<T extends abstract new (...args: any) => any> = T extends abstract new (...args: any) => infer R ? R : any;
interface ResultBox { value: number; }
type Concrete = new (count: number, tag: string) => ResultBox;
type Abstract = abstract new (count: number, tag: string) => ResultBox;
interface Inherited extends Abstract {}
declare const ctor: Concrete;
declare const base: Abstract;
const accepted: Abstract = ctor;
const inherited: Inherited = base;
const concreteArgs: LocalConstructorParameters<Concrete> = [1, 'ready'];
const abstractArgs: LocalConstructorParameters<Abstract> = concreteArgs;
const inheritedArgs: LocalConstructorParameters<Inherited> = abstractArgs;
const value: LocalInstanceType<Abstract> = new ctor(1, 'ready');
const inheritedValue: LocalInstanceType<Inherited> = value;
const read: number = inheritedValue.value;
class Counter {
    value: number;
    constructor(count: number) { this.value = count; }
}
type CounterConstructor = new (count: number) => Counter;
const counterConstructor: CounterConstructor = Counter;
const classArgs: LocalConstructorParameters<CounterConstructor> = [1];
const classValue: LocalInstanceType<CounterConstructor> = new counterConstructor(classArgs[0]);
const classRead: number = classValue.value;
type Empty = abstract new () => ResultBox;
const empty: LocalConstructorParameters<Empty> = [];
type AllNumbers = abstract new (...values: number[]) => ResultBox;
const numbers: LocalConstructorParameters<AllNumbers> = [1, 2];
const anyArguments: LocalConstructorParameters<any> = [1, 'ready'];
const dynamicValue: LocalInstanceType<any> = 1;
type Either = Abstract | Empty;
const unionArgs: LocalConstructorParameters<Either> = inheritedArgs;
const unionEmpty: LocalConstructorParameters<Either> = [];
