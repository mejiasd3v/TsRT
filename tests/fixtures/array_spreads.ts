const numbers: number[] = [1, 2];
const words: string[] = ["a"];
const pair: [number, boolean] = [3, true];
const numeric: number[] = [0, ...numbers, 4];
const mixed = [...pair, ...words, ...numeric];
const all: (number | boolean | string)[] = mixed;
const empty: never[] = [...[]];
function spreadUnion(value: number[] | [string, boolean]): (number | string | boolean)[] {
    return [...value];
}
const fromUnion: (number | string | boolean)[] = spreadUnion(numbers);
const conditional = [...(true ? numbers : []), 5];
function spreadConstrained<T extends number[]>(array: T): number[] {
    return [...array];
}
const nested: number[] = [...[...numbers, 3]];
