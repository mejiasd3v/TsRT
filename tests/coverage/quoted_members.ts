interface QuotedSettings {
    readonly "display-name": string;
    "maybe"?: number;
    0x10: boolean;
    "01": string;
    "": string;
    "get-value"(): number;
}
const settings: QuotedSettings = { 'display-name': "ready", "16": true, "01": "leading", "": "empty", "get-value": () => 1 };
const label: string = settings["display-name"];
const value: boolean = settings[16];
const leading: string = settings["01"];
const empty: string = settings[""];
const called: number = settings["get-value"]();
const optional: number | undefined = settings.maybe;
settings["maybe"] = 1;
settings["16"] = false;
const numberShape = { 16: true };
const stringShape: { "16": boolean } = numberShape;
const asNumber: { 0x10: boolean } = stringShape;
const dotted: { "ready": string } = { ready: "yes" };
const text: string = dotted.ready;
type QuotedNumericKey = keyof { "16": boolean };
type NumericKey = keyof { 0x10: boolean };
const quotedKey: QuotedNumericKey = "16";
const numericKey: NumericKey = 16;
const keyedValue: QuotedSettings["display-name"] = label;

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
