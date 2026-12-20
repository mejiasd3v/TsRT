const ambientBefore: number = ambientCount;
const calledBefore: string = ambientEcho<string>("hello");
declare let ambientCount: number;
declare var ambientTitle: string, ambientEnabled: boolean;
declare var ambientTitle: string;
declare const ambientKey: 0 | 1;
declare function ambientEcho<T>(value: T): T;
declare interface AmbientDictionary<T> {
    readonly [name: string]: T | undefined;
    [index: number]: T;
    readonly 0: T;
}
interface AmbientNumbers extends AmbientDictionary<number> {
    1: number;
}
declare const ambientNumbers: AmbientNumbers;
declare const ambientName: string;
const indexedName: number | undefined = ambientNumbers[ambientName];
const indexedNumber: number = ambientNumbers[0x1];
const indexedUnion: number = ambientNumbers[ambientKey];
ambientNumbers[2] = ambientCount;
let assignedAmbient: number | string = "";
assignedAmbient = ambientCount;
const narrowedAmbient: number = assignedAmbient;
const numericMembers: { 0: string; 2: number } = ["zero", true, 2];
const numericMember: number = numericMembers["2"];
const normalizedMember: { 1000: string } = { 1e3: ambientTitle };
const normalizedRead: string = normalizedMember[1_000];
const signedZero: string = numericMembers[-0];
const grid: { [row: number]: string } = ["row"];
declare function dictionaryValue<T>(source: { [key: string]: T }): T;
const inferredDictionaryValue: number = dictionaryValue({ first: 1 });
const oneOfTwoDictionaries: { [key: string]: "red" } | { [key: string]: "blue" } = { color: "red" };
var mergedVariable: string | number = "";
var mergedVariable: string | number = 1;
const narrowedMergedVariable: number = mergedVariable;
