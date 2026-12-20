interface Box<T> {
    value?: T;
}
type Pair<T, U,> = { first: T; second: U };
type Nested<T> = Box<Box<Pair<T, number>>>;

function identity<T>(value: T): T { return value; }
function pair<T, U>(first: T, second: U): Pair<T, U> { return { first, second }; }

const result = identity<Box<Box<number>>>({ value: { value: 1 } });
const union = identity /* call */ <(string | number)[] /* erased */>([1, "two"]);
const explicit = pair<string, number>("three", 4);
const inferred = pair("five", 6);
const nested: Nested<string> = { value: { value: explicit } };

function compare(left: number, right: number): boolean {
    return left < right && left >> 1 >= right;
}
