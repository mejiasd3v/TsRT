type Root = Wrapper<Expression>;
interface Wrapper<T> { root: T; }
type Expression = Literal | Name;
type Link = Expression | Block;
interface Literal { kind: "str"; parent: Link; text: string; }
interface Name { kind: "id"; parent: Link; id: number; }
interface Block { kind: "block"; parent: Link; }

function ancestor(source: Root, node: Link) {
    while (node) {
        const name = node && source.root;
        const wrong: number = name;
        node = node.parent;
    }
}

interface Entry { message: string; next?: Entry; }
function chain(text: string | Entry | undefined) {
    while (text) {
        const name = typeof text === "string" ? text : text.message;
        const wrong: number = name;
        text = typeof text === "string" ? undefined : text.next;
        const bad: string = text;
    }
}

function choose(x: number | boolean | string, flag: boolean) {
    stop: while (typeof x !== "number") {
        if (flag) {
            x = 1;
            break stop;
        }
        x = "no";
        break;
    }
    const ok: number | string = x;
    const bad: string = x;
}

type PathPart = PathLeaf | PathBranch;
interface PathLeaf { kind: "leaf"; text: string; }
interface PathBranch { kind: "branch"; left: PathPart; right: PathLeaf; }
declare function isLeaf(node: PathPart): node is PathLeaf;
function comparePaths(a: PathPart, b: PathPart): boolean {
    while (!isLeaf(a) || !isLeaf(b)) {
        if (!isLeaf(a) && !isLeaf(b) && a.right.text === b.right.text) {
            const wrong: PathLeaf = b;
            a = a.left;
            b = b.left;
        }
        else {
            return false;
        }
    }
    const late: PathBranch = a;
    return a.text === b.text;
}
