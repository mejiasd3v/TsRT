declare enum InternalSymbolName {
    Call = "__call",
    New = "__new"
}
type Escaped = (string & { __escapedIdentifier: void }) | (void & { __escapedIdentifier: void }) | InternalSymbolName;
type Key = string & Escaped;
type ReversedKey = Escaped & string;
declare const tagged: string & { __escapedIdentifier: void };
declare const key: Key;
const preserved: Key = tagged;
const enumKey: ReversedKey = InternalSymbolName.Call;
const rawString: string = key;
const swapped: ReversedKey = key;
declare const impossible: string & (number | boolean);
const neverString: never = impossible;

interface EscapedMap<T> { key: Escaped; value: T; }
interface PlainMap<T> { key: string; value: T; }
function visit<T, U>(map: EscapedMap<T>, callback: (value: T, key: Escaped) => U | undefined): U | undefined;
function visit<T, U>(map: PlainMap<T>, callback: (value: T, key: string) => U | undefined): U | undefined;
function visit<T, U>(map: EscapedMap<T> | PlainMap<T>, callback: (value: T, key: string & Escaped) => U | undefined): U | undefined {
    return callback(map.value, map.key as string & Escaped);
}
declare const escapedMap: EscapedMap<number>;
declare const plainMap: PlainMap<number>;
declare function escapedCallback(value: number, key: Escaped): Escaped | undefined;
declare function plainCallback(value: number, key: string): string | undefined;
const escapedResult: Escaped | undefined = visit(escapedMap, escapedCallback);
const plainResult: string | undefined = visit(plainMap, plainCallback);
