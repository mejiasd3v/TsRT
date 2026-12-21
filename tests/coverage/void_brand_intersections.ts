declare enum InternalSymbolName { Default = "default", Computed = "__computed" }
type VoidBrand = void & { __escapedIdentifier: void };
type __String = (string & { __escapedIdentifier: void }) | VoidBrand | InternalSymbolName;
declare const value: VoidBrand;
declare const escaped: __String;
declare const plain: string;
const projectVoid: void = value;
const projectBrand: { __escapedIdentifier: void } = value;
const symbolName: __String = InternalSymbolName.Default;
const cast: __String = plain as __String;
const compare: boolean = escaped === plain;
declare function lookup(key: __String): number;
const use: number = lookup(cast);
