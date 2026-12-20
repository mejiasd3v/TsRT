interface CommentRange { pos: number; end: number; }
interface SynthesizedComment extends CommentRange { text: string; pos: -1; end: -1; }
const comment: SynthesizedComment = { pos: -1, end: -1, text: "generated" };
const sentinel: -1 = comment.pos;
const fraction: -0.5 = -5e-1;
const radix: -16 = -0x10;
const zero: -0 = 0;
function keep<T>(value: T): T { return value; }
const precise: -1 = keep(-1);

interface FunctionDeclaration { kind: 1; name: string; }
interface MethodDeclaration { kind: 2; name: string; }
type SignatureDeclaration = FunctionDeclaration | MethodDeclaration;
interface SignatureDeclarationBase { kind: SignatureDeclaration["kind"]; }
const signature: SignatureDeclarationBase = { kind: 2 };
const kind: 1 | 2 = signature.kind;
type Pair = [number, boolean];
const pairLength: Pair["length"] = 2;
const pairValue: Pair["1"] = true;
const pairElement: Pair[number] = 4;
type RecordShape = { [name: string]: number; item: 1; 0: 2 };
const byName: RecordShape["absent"] = 3;
const byNumber: RecordShape[0] = 2;
const byUnion: RecordShape["item" | 0] = 1;
const arrayElem: string[][number] = "value";
const firstChar: string[0] = "x";
type Words = { string: 1; symbol: 2; key?: number; 3: 4; };
const keyName: keyof Words = "string";
const keyNumber: keyof Words = 3;
const keyUnion: keyof ({ common: number; local: string } | { common: boolean; other: number }) = "common";
const keyIntersection: keyof ({ left: number } & { right: number }) = "right";
type Selected<T, K extends keyof T> = T[K];
const selected: Selected<Words, "symbol"> = 2;
const selectedOptional: Selected<Words, "key"> = undefined;
type ProjectValue<T extends { value: number }> = T["value"];
const override: ProjectValue<{ value: 3 }> = 3;
function get<T, K extends keyof T>(object: T, key: K): T[K] { return object[key]; }
const fromGet: string = get({ name: "ok", size: 2 }, "name");
const chosen: number = get({ name: "ok", size: 2 }, "size");
declare const words: Words;
declare const stringKey: "string";
const keyedWord: 1 = words[stringKey];
