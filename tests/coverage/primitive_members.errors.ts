interface Number {
    convertMember(value: number): number;
    convertMember(value: string, radix: number): string;
    toFixed(value: "auto"): boolean;
    formatMember?(): string;
}
interface Number {
    convertMember(value: boolean): boolean;
}

function primitiveMemberErrors(n: Number, text: string, flag: boolean): number {
    const primitive: number = n;
    const absent = n.missingMember;
    const invalidCharacter = text["charAt"]("invalid");
    const possiblyMissing: string = text.at(100);
    const badKey = flag.hasOwnProperty(false);
    const tooManyDigits = n.toExponential(2, 3);

    n.toFixed(false);
    n.convertMember("3");
    n.convertMember(1, "bad");
    n.convertMember();
    n.convertMember(1, 2, 3);
    n.formatMember();
    return n.valueOf();
}

function noPrimitiveShadow(value: number): number {
    interface Number { localOnly(): string }
    const missing = value.localOnly();
    return value.valueOf();
}

const wrongStringForm: { toString(): number } = {};
const wrongOptionalStringForm: { toString?: number } = {};
function requireNumberForm(x: { toString(): number }): void {}
requireNumberForm({});

function compareBoxed<T, U>(left: T, right: U, boxed: Object): boolean {
    const related = left < boxed;
    const same = left === left;
    const differentOrder = left < right;
    return left === right;
}
