type Pair = [number, string];
interface Reader<T> { value: T; pair(input: T): [T, number]; }
interface TextReader extends Reader<string> {}
const badSlot: Pair = [1, false];
const short: Pair = [1];
function measure(reader: TextReader): number {
    const wrongArg = reader.pair(4);
    const pair = reader.pair(reader.value);
    const wrongResult: number = pair[0];
    const beyond = pair[2];
    const wrongInherited: number = reader.value;
    return pair[0];
}
