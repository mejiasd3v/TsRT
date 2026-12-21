declare function mapValue<T, U>(value: T, f: (item: T) => U): U;
declare const pair: [number, string];
const converted: string = mapValue(pair, ([count, label]) => {
    const checked: number = count;
    return label + checked;
});

const read: (value: [number, string]) => string = ([, label]) => label;
function typed([value, text]: [number, string]): string {
    return text + value;
}
function inferredDefault([count, label] = [1, "default"]): string {
    return label + count;
}
function annotatedDefault([count, label]: [number, string] = [1, "default"]): string {
    return label + count;
}
