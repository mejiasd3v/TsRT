type Row = [string, number];
interface Reader<T> { value: T; pair(input: T): [T, number]; }
interface TextReader extends Reader<string> { print(input: Row): string; }
function make(reader: TextReader): Row {
    const items = reader.pair(reader.value);
    const label = reader.print(items);
    const count = items[1];
    return [label, count];
}
function inspect(reader: TextReader): string {
    const moved = make(reader);
    const display = moved[0];
    return display;
}
const empty: [] = [];
const emptyLength = empty.length;
