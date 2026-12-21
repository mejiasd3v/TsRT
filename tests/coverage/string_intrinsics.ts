declare namespace LetterCase {
    type Uppercase<S extends string> = intrinsic;
    type Lowercase<S extends string> = intrinsic;
    type Capitalize<S extends string> = intrinsic;
    type Uncapitalize<S extends string> = intrinsic;
}
declare namespace Ordinary { type Uppercase<T> = T; }
const union: LetterCase.Uppercase<"open" | "close"> = "CLOSE";
const lower: LetterCase.Lowercase<"ASCII"> = "ascii";
const capital: LetterCase.Capitalize<"mixedCASE"> = "MixedCASE";
const uncapital: LetterCase.Uncapitalize<"MixedCASE"> = "mixedCASE";
const empty: LetterCase.Capitalize<""> = "";
const broad: LetterCase.Uppercase<string> = "YES!";
const text: string = broad;
const nested: LetterCase.Lowercase<LetterCase.Uppercase<string>> = "hello";
const ordinary: Ordinary.Uppercase<"original"> = "original";
type Article<T extends string> = LetterCase.Capitalize<T>;
const article: Article<"readMe"> = "ReadMe";
type Categorize<T extends string> = LetterCase.Uppercase<T> extends "TEST" ? 1 : 0;
const matches: Categorize<"test"> = 1;
const misses: Categorize<"other"> = 0;
declare const field: LetterCase.Uppercase<"planet">;
interface Planet { PLANET: number; }
const data: Planet = { PLANET: 5 };
const distance: Planet[LetterCase.Uppercase<"planet">] = data[field];
declare function upper<T extends string>(value: T, expected: LetterCase.Uppercase<T>): void;
declare function lowercase<T extends string>(value: T, expected: LetterCase.Lowercase<T>): void;
declare function capitalize<T extends string>(value: T, expected: LetterCase.Capitalize<T>): void;
upper("abc", "ABC");
upper(`Straße`, `STRASSE`);
lowercase(`İ`, `i̇`);
lowercase(`ΟΣ`, `ος`);
capitalize(`ßeta`, `SSeta`);
capitalize(`𐐷 test`, `𐐏 test`);
