interface Number { readonly [index: number]: boolean; }
declare const word: string;
declare const index: number;
declare const stringKey: string;
declare const amount: Number;
const numeric: number = word[index];
const coerced = word["01"];
const unknown = word[stringKey];
word[0] = "z";
word["0"] = "z";
delete word[index];
const text: string = amount[index];
amount["3"] = true;
const missing = amount["x"];
