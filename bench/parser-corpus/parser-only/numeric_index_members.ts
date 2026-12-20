interface NumericMembers {
    readonly [slot: number]: string;
    readonly 0: string;
    readonly?: string;
}
interface StringMembers {
    [name: string]: number;
    readonly size: number;
}
type IndexedMembers = {
    readonly [index: number]: string,
    readonly 0x10: string,
};
type ContextualMember = { readonly(): string; 2?(value: string): string };

const readonly = "zero";
const numericMembers: NumericMembers = { 0: readonly, 0x10: "hex", 1_000: "large" };
const firstMember: string = numericMembers[0];
const indexedObject = { 0: readonly, 1_000: "large", readonly };
const indexedMember = indexedObject[1_000];
const contextualMember = indexedObject.readonly;
