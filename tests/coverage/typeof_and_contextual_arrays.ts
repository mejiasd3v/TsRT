const typeofLabel = typeof 0;
const typeofText: string = typeofLabel;
const typeofValid: boolean = typeof 0 === "number";
const typeofReverse: boolean = "function" === typeof 0;
const typeofConcat: string = typeof 0 + 1;

const matchesLiteralArray: "word"[] | number[] = ["word"];
const matchesNumberArray: "word"[] | number[] = [1, 2];
const matchesNestedArray: "word"[][] | number[][] = [["word"]];
const matchesMemberArray: { text: "word" }[] | number[] = [{ text: "word" }];

function useWords(values: "word"[] | number[]): "word" | number {
    return values[0];
}
const firstWord = useWords(["word"]);

function readObject(value: { text: string } | number | undefined): string {
    if (typeof value == "object") return value.text;
    return "missing";
}
