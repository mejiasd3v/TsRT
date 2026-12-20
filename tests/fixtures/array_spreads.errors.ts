const words: string[] = ["a"];
const numbers: number[] = [...words];
const afterNumber: number[] = [1, ...words];
const inferred = [...words, 1];
const requireNumbers: number[] = inferred;
const invalidNumber = [...1];
const invalidNull = [...null];
declare const unknownInput: unknown;
const invalidUnknown = [...unknownInput];
function maybe(value: number[] | undefined): number[] { return [...value]; }
const pair: [number, boolean] = [3, true];
const fromTuple = [...pair];
const incompatibleTuple: number[] = fromTuple;
const unknownArray = [1, ...undeclaredIterable];
