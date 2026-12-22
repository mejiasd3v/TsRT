function flowErrors(flag: boolean, invalid: number | undefined): number {
    for (let i = 0; i < 10; i++) {}
    const missing = i;
    while (invalid < 3) break;
    for (const value of [1, 2]) {
        value++;
        const wrong: string = value;
    }
    do {
        if (flag) return 4;
        break;
    } while (true);
    return "bad";
}

function iterationErrors(items: number[], flag: boolean, record: {p: number}): void {
    for (var item of items) {}
    const later: number = item;
    for (let value: number of items) {}
    for (let name: string in record) {}
    for (const bad of 12) {}
    for (const key in 12) {}
    let value = "text";
    for (value of items) {}
    const fixed = 1;
    for (fixed of items) {}
    for (let local = 1; flag; ++local) {}
    const missing = local;
}

interface SimpleName { tag: "simple"; text: string; }
interface QualifiedName { tag: "qualified"; left: ParsedName; }
type ParsedName = SimpleName | QualifiedName;
declare function qualify(name: ParsedName): QualifiedName;
declare function more(): boolean;
function readName(first: SimpleName): ParsedName {
    let name: ParsedName = first;
    while (more()) {
        const atEntry: SimpleName = name;
        if (more()) break;
        name = qualify(name);
    }
    const after: SimpleName = name;
    return name;
}

declare function finish<T extends ParsedName>(node: T, end?: number): T;
function finishName(first: SimpleName): ParsedName {
    let name: ParsedName = first;
    while (more()) {
        const part: QualifiedName = { tag: "qualified", left: name };
        const before: SimpleName = name;
        name = finish(part);
    }
    const zeroIterations: QualifiedName = name;
    return name;
}
