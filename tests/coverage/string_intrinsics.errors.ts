declare namespace LetterCase {
    type Uppercase<S extends string> = intrinsic;
    type Lowercase<S extends string> = intrinsic;
    type Capitalize<S extends string> = intrinsic;
    type Uncapitalize<S extends string> = intrinsic;
}
declare namespace Invalid {
    type UnknownIntrinsic<T extends string> = intrinsic;
    type Uppercase = intrinsic;
    type Lowercase<T, R> = intrinsic;
}
const invalidType: intrinsic = 1;
const literal: LetterCase.Uppercase<"open" | "close"> = "unavailable";
const broad: LetterCase.Uppercase<string> = "Mixed";
declare const text: string;
const unknownSpelling: LetterCase.Uppercase<string> = text;
declare const upperText: LetterCase.Uppercase<string>;
const wrongDomain: LetterCase.Capitalize<string> = upperText;
const wrongConstraint: LetterCase.Uppercase<1> = 1;
const wrongArity: LetterCase.Uppercase = "OK";
const uncapitalize: LetterCase.Uncapitalize<"MixedCASE"> = "MixedCase";
const missing: Invalid.Uppercase<string> = "abc";
declare function lower<T extends string>(value: T, expected: LetterCase.Lowercase<T>): void;
lower(`ΟΣ`, `οσ`);
