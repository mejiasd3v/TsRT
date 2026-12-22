declare const token: unique symbol;
declare const anySymbol: symbol;
declare const mixed: PropertyKey;
interface ReadOnlyIndex { readonly [key: PropertyKey]: number; }
declare const locked: ReadOnlyIndex;
locked.symbolic = 1;
locked[0] = 1;
locked[token] = 1;
locked[mixed] = 1;
interface SymbolsOnly { [key: symbol]: number; }
declare const isolated: SymbolsOnly;
isolated[token] = "wrong";
const missingText = isolated["token"];
const missingNumber = isolated[1];
const missingKey: keyof SymbolsOnly = "token";
interface IncorrectMember { [key: symbol]: number; [token]: string; }
interface IncorrectNumber { [key: string]: string; [key: number]: number; }
interface Duplicate { [key: PropertyKey]: number; [key: symbol]: number; }
interface WordsOnly { [key: string]: number; }
declare const wordMap: WordsOnly;
const wrongSymbol = wordMap[anySymbol];
type InvalidSymbol = WordsOnly[symbol];

declare enum Resolution { Members = "members", Exports = "exports" }
interface Symbols { count: number; }
interface SymbolLinks {
    members?: Symbols;
    exports?: Symbols;
}
function resolve(links: SymbolLinks | undefined, field: Resolution, early?: Symbols) {
    if (!links) return;
    links[field] = early || { count: 0 };
    const found: Symbols = links[field];
    const wrong: undefined = links[field];
    links[field] = undefined;
    const cleared: undefined = links[field];
    const absent: Symbols = links[field];
    links[field] = { count: "late" };
    links[field] = 1;
}
function recordCount(values: { hits: number; misses: number }, key: "hits" | "misses") {
    values[key] = 1;
    values[key] = "incorrect";
}
interface MixedFields { text?: string; count?: number; }
function replaceFields(data: MixedFields, other: MixedFields, field: "text" | "count") {
    if (field === "text") {
        data[field] = "ok";
        data = other;
        const wrong: number = data[field];
    }
    const mixed: string = data[field];
}
