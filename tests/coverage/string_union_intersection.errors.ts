declare enum InternalSymbolName {
    Call = "__call"
}
type Escaped = (string & { __escapedIdentifier: void }) | (void & { __escapedIdentifier: void }) | InternalSymbolName;
type Key = string & Escaped;
declare const raw: string;
declare const voidBrand: void & { __escapedIdentifier: void };
declare const key: Key;
const badRaw: Key = raw;
const badVoid: Key = voidBrand;
const badLiteral: Key = "__call";
declare function withKey(callback: (key: string & Escaped) => string): string;
const wrongResult: number = withKey(received => received);
withKey((received: number) => "wrong parameter");
const badReturn: Key = withKey(received => received);
