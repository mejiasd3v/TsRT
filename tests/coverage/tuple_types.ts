type EntryTuple<T> = [T, boolean];
type NestedTuple<T> = [EntryTuple<T>, []];

function flipTuple<L, R>(pair: [L, R]): [R, L] {
    return [pair[1], pair[0]];
}

function readTuple(entry: [number, string], index: number, position: 0 | 1) {
    const first: number = entry[0];
    const second: string = entry["1"];
    const dynamic: number | string = entry[index];
    const selected: number | string = entry[position];
    const size: 2 = entry.length;
    return second;
}

const nestedTuple: NestedTuple<number> = [[3, true], []];
const emptyTuple: [] = nestedTuple[1];
const emptyLength: 0 = emptyTuple.length;
const flippedTuple = flipTuple([1, "one"]);
const literalIndex = 0;
const tupleLabel: string = flippedTuple[literalIndex];
const tupleCount: number = flippedTuple[1];
const tupleArray: (number | string)[] = flippedTuple;
const tupleChoice: [number, string] | [boolean] = [1, "one"];
const tupleResult = readTuple(tupleChoice, 1, 0);

const tupleLengthName = "length";
const namedTupleLength: 2 = flippedTuple[tupleLengthName];
