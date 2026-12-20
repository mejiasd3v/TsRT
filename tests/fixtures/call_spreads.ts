declare function fixed(a: number, b: string): string;
declare function addRest(head: number, ...tail: string[]): string;
declare function first<T>(...values: T[]): T;
declare function takeCallback(cb: (a: number) => string, code: number): string;
declare const pair: [number, string];
declare const punct: [number];
declare const words: string[];
declare const numeric: number[];
declare const empty: [];
const ok1: string = fixed(...pair);
const ok2: string = addRest(1, ...words);
const ok3: string = addRest(...pair);
const ok4: number = first(...numeric);
const ok5: number = first<number>(...numeric);
const ok6: string = takeCallback(a => a ? "yes" : "no", ...punct);
const ok7: string = fixed(42, "ok", ...empty);
interface SpreadParent {
    run(this: { ready: boolean }, ...values: string[]): string;
}
interface SpreadChild extends SpreadParent {
    ready: boolean;
}
declare const inherited: SpreadChild;
const ok8: string = inherited.run(...words);
const ok9: string = inherited["run"](...words);
