interface MethodOverloads {
    read(value: string): string;
    read(value: number): number;
    read(value: "cached"): boolean;
    read(value: "both"): "earlier";
}
interface MethodOverloads {
    read(value: string): number;
    read(value: "both"): "later";
}
declare const methods: MethodOverloads;
const latest: number = methods.read("name");
const literal: boolean = methods.read("cached");
const firstLiteral: "earlier" = methods.read("both");
const numeric: number = methods.read(3);
const keys: [string] = ["name"];
const spread: number = methods.read(...keys);

type StructMethods<T> = {
    read(value: T): T;
    read(value: number, fallback: T): T;
};
declare const structure: StructMethods<string>;
const text: string = structure.read("value");
const textWithFallback: string = structure.read(1, "fallback");

interface ReplaceText {
    replace(searchValue: string, replaceValue: string): string;
    replace(searchValue: string, replacer: (substring: string, ...args: any[]) => string): string;
}
declare const subject: ReplaceText;
const replaced: string = subject.replace("from", substring => substring);
const direct: string = subject.replace("from", "to");
