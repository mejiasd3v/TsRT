type Path = string & { __pathBrand: any };
type Mixed = number | string[] & { length: number } & ({ tag: "a" } | { tag: "b" });
type Leading = & { a: number } & { b: number };
type Grouped = ({ a: number } & { b: number })[];

interface Box<T> { value: T }
declare function readBox<T>(): Box<T>;
declare function readNumber(): number;
declare let condition: boolean;
let x = 1, y = 2, z = 3;

const path = "src/index.ts" as Path;
const legacy = <Path>"src/legacy.ts";
const nested = <Box<Box<number>>>readBox<Box<number>>();
const chains = x as number as unknown as number;
const precedence = x + y as number < z;
const useGeneric = readBox<{ a: number } & { b: number }>();
const choose = condition ? x = y : y < z ? (z as number) : <number>readNumber();
const grouped = (condition ? x : y) ? (x + y as number) * z : (1 as number).toFixed();
const record = ({ as: x } as { as: number }).as;
const literal = [1, 2] as const;
const object = <const>{ a: 1 };

let as = 1;
let asi = 2
as + asi;

const multiline = condition
    ? x
    : y;

const comment = <number> /* keep */ y;
const trivia = condition /* left */ ? x : /* right */ z;
function returnValue() {
    return <number> // keep the value on the return statement
        x;
}
