declare const callOnly: { (value: number): string };
declare const constructOnly: { new (value: number): string };
declare const numeric: { new (value: number): string };
declare const text: { new (value: string): string };
declare const returnsNumber: { new (value: number): number };
const differentKinds = callOnly === constructOnly;
const differentInputs = numeric === text;
const differentResults = numeric === returnsNumber;
