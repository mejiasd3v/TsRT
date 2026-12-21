declare function mapValue<T, U>(value: T, f: (item: T) => U): U;
declare const pair: [number, string];
const converted: string = mapValue(pair, ([count, label]) => {
    const bad: number = label;
    const good: number = count;
    return label + good;
});
function typed([value, text]: [number, string]): string {
    const bad: string = value;
    return text + bad;
}
function implicit([first, second]): string {
    return first + second;
}
function inferredDefault([count, label] = [1, "default"]): string {
    const bad: string = count;
    return label + bad;
}
