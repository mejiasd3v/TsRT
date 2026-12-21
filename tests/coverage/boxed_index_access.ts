interface String { extraLabel(): string; }
interface Number { [index: number]: boolean; }
declare const word: string;
declare const key: number;
declare const amount: number;
declare const wrapped: Number;
const direct: string = word[0];
const decimal: string = word[1.25];
const textual: string = word["2"];
const signed: string = word["-1"];
const variable: string = word[key];
const declared: boolean = amount[key];
const inherited: boolean = wrapped["1"];
const charCount: number = word["length"];
const fromType: string[number] = variable;
const validKey: keyof string = 0;
const numericStructure: { readonly [i: number]: string } = word;
declare const union: string | string[];
declare const readOnly: string | ReadonlyArray<string>;
declare const unionKey: number;
const first: string = union[0];
const other: string = readOnly[unionKey];
