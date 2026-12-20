const impossible = typeof 0 === "made-up";
const wrongLabel: "number" = typeof 0;
const mixed: "word"[] | number[] = ["word", 1];
const wrongValue: "word"[] | number[] = ["other"];
const wrongElement: "word"[] | number[] = [false];
const wrongMember: { label: "word" }[] | number[] = [{ label: "word", unknown: 1 }];
const mixedNested: "word"[][] | number[][] = [["word"], [1]];

function useArray(values: "word"[] | number[]): void {}
useArray(["word", 1]);
useArray([false]);
