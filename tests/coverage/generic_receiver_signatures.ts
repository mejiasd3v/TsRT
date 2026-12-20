interface ApplyMethod {
    apply<T, R>(this: (this: T) => R, thisArg: T): R;
}
interface Named {
    name: string;
}
interface NamedReader extends ApplyMethod {
    (this: Named): string;
}
interface Labelled extends Named {
    tag: number;
}
declare const readName: NamedReader;
declare const named: Named;
declare const labelled: Labelled;
let implicit: string = readName.apply(named);
let narrower: string = readName.apply(labelled);
let explicit: string = readName.apply<Named, string>(named);
let explicitNarrower: string = readName.apply<Labelled, string>(labelled);
declare const args: [Named];
let spread: string = readName.apply(...args);
