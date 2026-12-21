interface Box<T> { value: T; }
type ValueOf<T> = T extends Box<infer U> ? U : T;
type Extracted<T extends readonly unknown[]> = { -readonly [P in keyof T]: ValueOf<T[P]> };
type Kept<T extends readonly unknown[]> = { [P in keyof T]: ValueOf<T[P]> };
declare const full: readonly [Box<number>, Box<string>];
declare function collect<T extends readonly unknown[] | []>(values: T): Extracted<T>;
const collected = collect(full);
const swapped: [string, number] = collected;
const wrapped: Box<number> = collected[0];
const missing = collected[2];
collected[0] = "wrong";
const illegal = collect(123);
declare const kept: Kept<typeof full>;
kept[0] = 5;
