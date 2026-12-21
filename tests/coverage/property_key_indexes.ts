declare const token: unique symbol;
declare const otherToken: unique symbol;
declare const anySymbol: symbol;
declare const mixed: PropertyKey;
interface Stock {
    [key: PropertyKey]: number;
}
interface Specified extends Stock {
    [token]: 1;
}
declare const stock: Specified;
stock["item"] = 1;
stock[4] = 4;
stock[anySymbol] = 3;
stock[mixed] = 9;
const literal: 1 = stock[token];
const symbolFallback: number = stock[otherToken];
const stringFallback: number = stock["unlisted"];
const numberFallback: number = stock[42];
const keyAlias: keyof Stock = anySymbol;
const numberType: Stock[number] = 2;
const stringType: Stock[string] = 8;
const symbolType: Stock[symbol] = 9;
const uniqueType: Stock[typeof token] = 1;
const allTypes: Stock[PropertyKey] = 6;
interface MixedKinds { [x: string]: string | number; [x: number]: number; [x: symbol]: boolean; }
declare const mixedKinds: MixedKinds;
const sparseSymbol: boolean = mixedKinds[token];
const preciseNumber: number = mixedKinds["5"];
const noncanonical: string | number = mixedKinds["05"];
