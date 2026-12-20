declare let ambientUntyped;
declare function needsType(value: number);
declare function needsArg(value: number): string;
const wrongAmbientArg = needsArg("wrong");
const missingAmbientArg = needsArg();
const wrongAmbientReturn: number = needsArg(2);
declare const ambientFixed: number;
ambientFixed = 1;
declare interface AmbientBadIndex {
    [label: string]: number;
    [item: number]: string;
    wrong: string;
}
interface AmbientReadonly {
    readonly [index: number]: number;
    readonly 0: number;
    readonly named: number;
}
declare const ambientReadonly: AmbientReadonly;
ambientReadonly[0] = 3;
ambientReadonly[1] = 3;
ambientReadonly.named = 3;
const invalidIndex = ambientReadonly[false];
const absentIndex = ambientReadonly["missing"];
const wrongIndexedLiteral: { [name: string]: number } = { count: "wrong" };
const duplicateNumericMember = { 1000: "left", 1e3: "right" };
const invalidTupleObject: { 0: string; 2: number } = ["zero", true, "wrong"];
declare let ambientChoice: boolean;
let beforeBranch: string | number = "";
if (ambientChoice) beforeBranch = 1;
const afterBranch: string = beforeBranch;
declare function dictionaryValue<T>(source: { [key: string]: T }): T;
const wrongInferredValue: string = dictionaryValue({ first: 1 });
declare var inconsistentAmbient: number;
declare var inconsistentAmbient: string;
var unknownNested: MissingOuter<MissingInner<MissingLeaf>> = 1;
