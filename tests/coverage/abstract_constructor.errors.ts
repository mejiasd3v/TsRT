type LocalConstructorParameters<T extends abstract new (...args: any) => any> = T extends abstract new (...args: infer P) => any ? P : never;
type LocalInstanceType<T extends abstract new (...args: any) => any> = T extends abstract new (...args: any) => infer R ? R : any;
interface ResultBox { value: number; }
type Concrete = new (count: number, tag: string) => ResultBox;
type Abstract = abstract new (count: number, tag: string) => ResultBox;
interface Inherited extends Abstract {}
declare const base: Abstract;
declare const ctor: Concrete;
declare const inherited: Inherited;
const wrong: Concrete = base;
const wrongInherited: Concrete = inherited;
const wrongSignature: abstract new (count: string, tag: string) => ResultBox = ctor;
new base(1, 'test');
new inherited(1, 'test');
new base(wrongName);
new ctor('wrong', 'tag');
const argumentsWrong: LocalConstructorParameters<Abstract> = ['wrong', 'tag'];
const instanceWrong: LocalInstanceType<Abstract> = { value: 'wrong' };
const anyArguments: LocalConstructorParameters<any> = [];
const unknownElement: number = anyArguments[0];
type InvalidParameter = LocalConstructorParameters<() => ResultBox>;
type InvalidInstance = LocalInstanceType<ResultBox>;
function make<T extends Abstract>(value: T): void { new value(1, 'tag'); }
