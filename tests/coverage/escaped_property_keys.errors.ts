interface EscapeTable { readonly "\u0061": number; "\t": string; "\u2028": boolean; }
const table: EscapeTable = { a: 2, "\t": "tab", "\u2028": true };
const unicode: boolean = table["\u2028"];
const key: keyof EscapeTable = "\x61";
const wrong: keyof EscapeTable = "b";
const access: number = table["\x09"];
const indexed: EscapeTable["\u0061"] = "str";
table["\x61"] = 3;
const duplicate = { a: 1, "\x61": 2 };
const map = { "\0": 0, "\r": 1, "\v": 2, "\f": 3, "\b": 4, "\\": 5, "\"": 6, "\'": 7, "\`": 8 };
const lookup: number = map["\u0000"];

declare let obj: { a: string | number };
if (typeof obj["\u0061"] === "string") {
    const ok: string = obj.a;
    obj["\x61"] = 1;
    const bad: string = obj.a;
}
declare const pair: [boolean, string];
const index: "\x31" = "1";
const second: string = pair[index];
const past: number = pair["\x34"];

type FromKeys = { [K in keyof EscapeTable]: EscapeTable[K] };
declare const copy: FromKeys;
const tab: number = copy["\x09"];
declare const either: { a: number } | { "\n": string };
if ("a" in either) { const mismatch: string = either.a; }
if ("\x0a" in either) { const mismatch: number = either["\n"]; }
declare const first: "\x61bcdefghijklmnopq";
type LongKey = { [K in "abcdefghijklmnopq"]: number };
declare const long: LongKey;
const longMismatch: string = long.abcdefghijklmnopq;
