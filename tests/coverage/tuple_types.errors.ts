const wrongSlot: [number, string] = [1, false];
const missingSlot: [number, string] = [1];
const extraSlot: [] = [1];
const ordinaryList: number[] = [1, 2];
const notAFixedPair: [number, number] = ordinaryList;

function checkPositions(data: [number, string], pos: number, selected: 0 | 2): number {
    const invalid = data[2];
    const negative = data[-1];
    const decimal = data[1.5];
    const badKey = data["01"];
    const invalidSelected = data[selected];
    const mismatch: boolean = data[1];
    const dynamic: number = data[pos];
    const wrongLength: 3 = data.length;
    return data[0];
}

function needTuple(pair: [number, string]): number {
    return pair[0];
}

needTuple([1]);
needTuple([false, "label"]);

function checkTupleUnion(pair: [number] | [number, string], mixed: [number] | { text: string }) {
    const beyondBoth = pair[4];
    const missingNumericMember = mixed[0];
    const noncanonicalIndex = pair["1e0"];
}
