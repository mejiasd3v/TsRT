interface BindingContext {
    startLexicalEnvironment(): void;
    resumeLexicalEnvironment(): void;
    endLexicalEnvironment(): string[];
    hoistVariableDeclaration(name: string): void;
}
function fromContext(context: BindingContext): string[] {
    const { startLexicalEnvironment, resumeLexicalEnvironment, endLexicalEnvironment, hoistVariableDeclaration, } = context;
    startLexicalEnvironment();
    resumeLexicalEnvironment();
    hoistVariableDeclaration("scope");
    return endLexicalEnvironment();
}
interface EmitFileNames {
    declarationFilePath: string;
}
interface SourceFile { kind: "source"; }
interface Bundle { kind: "bundle"; }
function getDeclarationDiagnosticsFromFile({ declarationFilePath }: EmitFileNames, sourceFileOrBundle: SourceFile | Bundle) {
    const path: string = declarationFilePath;
    const kind: "source" | "bundle" = sourceFileOrBundle.kind;
    return path;
}
const bindingOrigin = { nested: { first: 1 }, optionalValue: "hello", 7: true };
const { nested: { first: primary }, optionalValue: label, 7: numericKey } = bindingOrigin;
const firstIsNumber: number = primary;
const labelIsString: string = label;
const flagIsBoolean: boolean = numericKey;
let { nested: { first: writable } } = bindingOrigin;
writable = 3;
{
    const { nested: { first: writable } } = {nested: {first: "local"}};
    const local: string = writable;
}
const outerDefault = "outer";
function typedDefaults({nested: {first = 1}, note: alias = outerDefault}: {nested: {first?: number}, note?: string}, count = first) {
    const outerDefault = 4;
    const text: string = alias;
    const cardinal: number = count;
    return text;
}
const text: string = typedDefaults({nested: {}});
function inferredDefaults({offset = 1, caption = "none"}) {
    const step: number = offset;
    const title: string = caption;
    return title;
}
inferredDefaults({caption: "set"});
function wholeTyped({size}: {size: number} = {size: 4}) { return size; }
function wholeInferred({distance} = {distance: 4}) { return distance; }
const whole: number = wholeTyped() + wholeInferred({distance: 2});
const { absent: added = 42 } = {};
const preservedLiteral: 42 = added;
const { fallback = 2 } = {fallback: "string"};
const defaultUnion: string | 2 = fallback;
let { choice }: {choice: 1 | 2} = {choice: 1};
const firstChoice: 1 = choice;
choice = 2;
const nextChoice: 2 = choice;
const { definite }: {definite?: number} = {definite: 3};
const definiteNumber: number = definite;
var { counter: bindingCounter } = {counter: 2};
for (let index = 0; index < 2; index++) {
    const { "literal": localNumber } = {literal: bindingCounter};
    const checkedNumber: number = localNumber;
    bindingCounter = checkedNumber;
}
