interface WalkNode {
    kind: string;
    value: number;
}
declare function forEachChild(node: WalkNode, visitor: (child: WalkNode) => void): void;
declare const walkRoot: WalkNode;
const threshold = 4;
forEachChild(walkRoot, n => {
    const value: number = n.value + threshold;
    return value;
});
interface WalkSymbol { name: string; }
function getSymbolWalker(accept: (symbol: WalkSymbol) => boolean = () => true) {
    return accept;
}
const accepted: boolean = getSymbolWalker()({name: "entry"});
interface ReaderHost {
    readFile(path: string, encoding?: string): string;
}
declare const host: ReaderHost;
const reader: ReaderHost = { readFile: (path, encoding) => host.readFile(path, encoding) };
const contents: string = reader.readFile("file.ts");
const baseAdder = (base: number) => (step: number): number => base + step;
const value: number = baseAdder(1)(2);
const identityExpression = <T>(input: T) => input;
const literalResult: "literal" = identityExpression("literal");
const functionIdentity = function <T>(input: T): T { return input; };
const fromExplicit: string = functionIdentity<string>("explicit");
const countDown = function count(index: number): number {
    if (index === 0) { return 0; }
    return count(index - 1);
};
const counted: number = countDown(3);
const useFunctionLocal = function wrapper(base: number) {
    const localIncrement = base + threshold;
    function step(n: number) { return n + localIncrement; }
    return step(2);
};
const total: number = useFunctionLocal(4);
const lexicalName = "outside";
const shadowInCallback = function (lexicalName: number) { return lexicalName + 1; };
const insideShadow: number = shadowInCallback(4);
const outsideShadow: string = lexicalName;
const arrowWithDefault = (n = 2) => n + 2;
const fromDefault: number = arrowWithDefault();
const bindParameter = ({length}: {length: number}) => length;
const fromPattern: number = bindParameter({length: 4});
const iifeResult: number = (function (v: number) { return v + 1; })(4);
const conditionalCallback: (v: number) => string = threshold > 2 ? v => v.toString() : v => v.toFixed();
const fromConditional: string = conditionalCallback(2);
declare function spanMap<T, U>(values: T[], transform: (element: T) => U): U[];
const flags = spanMap([1, 2], value => value === 1);
const flag: boolean = flags[0];
const labels = spanMap<number, string>([1, 2], value => value.toString());
const label: string = labels[0];
declare function delayedPair<T>(convert: (item: T) => string, value: T): string;
const paired: string = delayedPair(item => item.toFixed(), 2);
const inheritedTyped: <T>(item: T) => T = <T>(item: T) => item;
const inheritedResult: number = inheritedTyped(3);
const implicitIife: number = (n => n + 1)(4);
const implicitFunctionIife: number = (function(n) { return n + 1; })(4);
const asserted = ((n) => n) as (n: number) => number;
const fromAssertion: number = asserted(1);
const captureConstant: number | string = 1;
const capture = () => captureConstant;
const capturedNumber: number = capture();
