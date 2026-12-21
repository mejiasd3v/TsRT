interface Box<T> { value: T; }
type ValueOf<T> = T extends Box<infer U> ? U : T;
type Extracted<T extends readonly unknown[]> = { -readonly [P in keyof T]: ValueOf<T[P]> };
type Projected<T> = { [P in keyof T]: ValueOf<T[P]> };
declare const full: readonly [Box<number>, Box<string>, null];
declare const array: readonly Box<number>[];
declare function collect<T extends readonly unknown[] | []>(values: T): Extracted<T>;
const explicit: [number, string, null] = collect(full);
explicit[0] = 3;
const alsoMutable: number[] = collect(array);
alsoMutable[0] = 4;
declare const table: Projected<{ readonly x: Box<number>; y?: Box<string>; }>;
const x: number = table.x;
const y: string | undefined = table.y;
declare const firstBox: Box<number>;
declare const secondBox: Box<string>;
const inferred: [number, string] = collect([firstBox, secondBox]);
