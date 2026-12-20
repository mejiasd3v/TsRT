interface GenericBox<T> { value?: T; }
type GenericAlias<T> = GenericBox<T>;
type Plain = number;

function identity<T>(value: T): T {
    return value;
}
function wrongBody<T>(value: T): T {
    return 1;
}
function wrongRead<T>(value: T): number {
    return value;
}
function wrongMember<T>(value: T): number {
    return value.length;
}
function read<T>(value: GenericAlias<T>): T | undefined {
    return value.value;
}
function two<A, B>(a: A, b: B): B {
    return b;
}

const wrongExplicit = identity<string>(3);
const wrongInference: number = identity("value");
const wrongBox: GenericBox<string> = { value: 1 };
const wrongAlias: GenericAlias<number> = { value: false };
const missingParam: GenericBox = {};
const extraParam: GenericAlias<number, string> = {};
const nonGenericBox: Plain<number> = 1;
const wrongTypeArgCount = two<number>(1, true);
const wrongArgCount = identity<number>();
const absent: number = read({ value: 3 });
