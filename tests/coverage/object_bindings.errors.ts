interface BindingSide { item: number; }
interface EmptySide { other: number; }
declare const inputSide: BindingSide | EmptySide;
const { item } = inputSide;
const { missing } = { known: 1 };
const { wrong = "text" }: { wrong?: number } = {};
const { fixed } = { fixed: 4 };
fixed = 7;
let { changeable } = { changeable: 4 };
changeable = "not a number";
function typedParameter({ value }: { value: number }) { return value; }
typedParameter({value: "text"});
function wrongDefault({ at = "text" }: { at?: number }) { return at; }
function optionalPattern({ optional }?: {optional: number}) { return optional; }
function missingParameter({ missingType }) { return missingType; }
function laterPattern({ one = two, two = 2 }: {one?: number, two?: number}) { return one; }
function samePattern({ again = again }: {again?: number}) { return again; }
function shadowedPattern({ shadow }: {shadow: number}) { let shadow = 3; return shadow; }
const beforeBinding: number = forwardName;
const { forwardName } = {forwardName: 9};
const { withoutInitializer };
declare const perhapsNull: { other: number } | null | undefined;
const {} = perhapsNull;
function wholeSelf({ whole }: {whole: number} = {whole}) { return whole; }
