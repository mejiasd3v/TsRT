interface ApplyMethod {
    apply<T, R>(this: (this: T) => R, thisArg: T): R;
}
interface Named {
    name: string;
}
interface NamedReader extends ApplyMethod {
    (this: Named): string;
}
interface Wrong {
    name: number;
}
declare const readName: NamedReader;
declare const named: Named;
declare const wrong: Wrong;
let badArg = readName.apply(wrong);
let badObject = readName.apply({ name: 7 });
let badReturn = readName.apply<Named, number>(named);
let badReceiver = readName.apply<Wrong, string>(wrong);
let badCount = readName.apply();
let detached = readName.apply;
let noReceiver = detached(named);
let badResult: number = readName.apply(named);
declare const wrongArguments: [Wrong];
let badSpread = readName.apply(...wrongArguments);
