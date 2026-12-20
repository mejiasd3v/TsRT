interface Reader<T> {
    read(value: T): [T, number];
    reset?(): void;
    select<U, V>(label: U, value: V,): [U, V, T];
}

type Formatter = { print(label: string, count: number): string, title?: string };

function render(reader: Reader<number>, formatter: Formatter): string {
    const row = reader.read(7);
    return formatter.print("count", row[1]);
}
function select(reader: Reader<number>): [string, boolean, number] {
    return reader.select<string, boolean>("entry", true);
}
