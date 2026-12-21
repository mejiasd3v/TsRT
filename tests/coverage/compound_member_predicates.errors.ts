interface Identifier { text: string; }
interface Qualified { left: Identifier; right: Identifier; }
type Name = Identifier | Qualified;
interface Named { kind: "named"; name: Name; args?: Name[]; }
interface Other { kind: "other"; }
declare function isNamed(node: Named | Other): node is Named;
declare function isIdentifier(name: Name): name is Identifier;

function check(node: Named | Other, replacement: Name) {
    if (isNamed(node) && isIdentifier(node.name) && node.name.text === "Object" && node.args && node.args.length === 2) {
        const first: Name = node.args[0];
        const wrong: number = node.name.text;
        node.name = replacement;
        const stale = node.name.text;
    } else {
        const unknownName = node.name;
    }
}

function extract(node: Named | Other) {
    if (!isNamed(node) || !isIdentifier(node.name)) return;
    const text: string = node.name.text;
    const wrong = node.name.left;
}

function stopped(node: Named | Other) {
    for (;;) {
        if (isNamed(node) && isIdentifier(node.name)) break;
    }
    const wrong: number = node.name.text;
}

function maybeStopped(node: Named | Other, run: boolean) {
    for (; run;) {
        if (isNamed(node) && isIdentifier(node.name)) break;
    }
    if (isNamed(node)) {
        const unknownText = node.name.text;
    }
}

function compare(node: Named | Other) {
    if ((isNamed(node) && isIdentifier(node.name)) === true) {
        const unknownName = node.name;
    }
    if (!(isNamed(node) && isIdentifier(node.name))) return;
    const text: string = node.name.text;
    const wrong = node.name.left;
}
