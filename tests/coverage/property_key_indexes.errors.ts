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
