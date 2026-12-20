interface Object {
    reflectMember<T>(value: T): T;
}
interface Number {
    convertMember(value: number): number;
    convertMember(value: string, radix: number): string;
    toFixed(value: "auto"): boolean;
    formatMember?(): string;
}
interface Number {
    convertMember(value: boolean): boolean;
}
interface String {
    textIdentity<T>(value: T): T;
}
interface Boolean {
    logicalMember(value: boolean): boolean;
}

function readPrimitives(text: string, decimal: number, flag: boolean, key: symbol): string | undefined {
    const indexName = "charAt";
    const byIndex: string = text[indexName](0);
    const byDot: string = text.charAt(1);
    const code: number = text.charCodeAt(1);
    const extendedCode: number | undefined = text.codePointAt(0);
    const boolValue: boolean = flag.valueOf();
    const flags: boolean = flag.logicalMember(boolValue);
    const expDefault: string = decimal.toExponential();
    const expArg: string = decimal["toExponential"](undefined);
    const formatted: string = decimal.toPrecision(2);
    const custom: boolean = decimal.toFixed("auto");
    const standard: string = decimal.toFixed(2);
    const numberString: string = decimal.toString(16);
    const unionValue: number | string = decimal;
    const fromUnion: string = unionValue.toString();
    const property: boolean = text.hasOwnProperty(key);
    const inherited: boolean = text.propertyIsEnumerable("name");
    const prototype: boolean = text.isPrototypeOf({});
    const reflected: number = ({ entry: 1 }).reflectMember(1);
    const typed: string = text.textIdentity<string>("label");
    return text.at(0);
}

function readBoxes(n: Number, s: String, b: Boolean): boolean {
    const digitCount: number = s.length;
    const char: string = s["charAt"](0);
    const truth: boolean = b.valueOf();
    const projected: number = n.valueOf();
    const applied: boolean = n.convertMember(truth);
    const other: string = n.convertMember("3", 16);
    const boxedNumber: Number = projected;
    if (boxedNumber.formatMember !== undefined) {
        const label: string = boxedNumber.formatMember();
    }
    return applied;
}

function localInterfaceShadow(numberValue: number, objectValue: { toString(): number }): number {
    interface Number { localValue: number }
    const local: Number = { localValue: 3 };
    const numberAPI: string = numberValue.toExponential(2);
    const member: number = objectValue.toString();
    return local.localValue + member;
}

const inheritedStringForm: { toString(): string } = {};
const inheritedKeyLookup: { hasOwnProperty(v: PropertyKey): boolean } = {};
