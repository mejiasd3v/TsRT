declare enum InternalSymbolName { Default = "default", Computed = "__computed" }
type VoidBrand = void & { __escapedIdentifier: void };
type __String = (string & { __escapedIdentifier: void }) | VoidBrand | InternalSymbolName;
declare const value: VoidBrand;
declare const plain: string;
declare const nothing: void;
const wrongNumber: number = value;
const wrongVoid: VoidBrand = nothing;
const wrongNever: never = value;
const wrongUndefined: VoidBrand = undefined;
const wrongString: __String = plain;
const compare: boolean = value === plain;
const wrongDisjoint: void & string = undefined;
declare function lookup(key: __String): number;
lookup(plain);
