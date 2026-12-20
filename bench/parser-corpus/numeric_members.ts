interface NumericMembers {
    readonly 0: string;
    readonly?: string;
}
type IndexedMembers = { readonly 0x10?: string; 1_000: string };
type ContextualMember = { readonly(): string; 2?(): string };

const readonly = "zero";
const numericMembers: NumericMembers = { 0: readonly, readonly };
const firstMember: string = numericMembers[0];
const indexedObject: IndexedMembers = { 0x10: "hex", 1_000: "large" };
const indexedMember = indexedObject[1_000];
const contextualMember = numericMembers.readonly;
