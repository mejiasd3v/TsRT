interface QuotedSettings {
    readonly "display-name": string;
    "maybe"?: number;
    "16": boolean;
}
declare const settings: QuotedSettings;
settings["display-name"] = "wrong";
const wrongType: number = settings["display-name"];
const wrongOptional: number = settings.maybe;
settings[16] = "wrong";
const wrongShape: QuotedSettings = { "display-name": 2, 16: true };
const missing: QuotedSettings = { "display-name": "ready" };
const extra: QuotedSettings = { "display-name": "ready", "16": true, "unknown-key": 1 };
const wrongQuotedKey: keyof { "16": boolean } = 16;
const wrongNumericKey: keyof { 16: boolean } = "16";
type DuplicateType = { 0x10: string; "16": number };
interface DuplicateInterface { 0x10: string; "16": number; }
const duplicateObject = { 0x10: 1, "16": 2 };

type MixedReadonly = { readonly "x": string; x: string };
type MixedOptional = { "y"?: string; y: string };
interface InterfaceReadonly { readonly "x": string; x: string; }
interface InterfaceOptional { "y"?: string; y: string; }
interface Merge { readonly "z": string; }
interface Merge { z: string; }
interface NumberIndex { [key: number]: number; }
interface IndexMismatch extends NumberIndex { "16": string; }
type Choice = { kind: "one"; "count": number } | { kind: "two"; "count": boolean };
const badChoice: Choice = { kind: "one", "count": "wrong" };

interface NumericFirst {
    0x1(value: number): number;
    "1"(value: string): string;
}
interface StringFirst {
    "1"(value: number): number;
    0x1(value: string): string;
}
type NumericAlias = { 0x1(value: number): number; "1"(value: string): string };
declare const numericFirst: NumericFirst;
declare const stringFirst: StringFirst;
declare const numericAlias: NumericAlias;
const nr: string = numericFirst["1"]("a");
const sr: string = stringFirst[1]("a");
const na: string = numericAlias[1]("a");
const validNumericKey: keyof NumericFirst = 1;
const validStringKey: keyof StringFirst = "1";
const validAliasKey: keyof NumericAlias = 1;
const badNumericKey: keyof NumericFirst = "1";
const badStringKey: keyof StringFirst = 1;
const badAliasKey: keyof NumericAlias = "1";
