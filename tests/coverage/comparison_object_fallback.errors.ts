interface Entry { id: number; }
declare function find(): Entry;
declare const entry: Entry;
const value = entry.id !== 0 || find();
const precise: true | Entry = value;
const wrong: false | Entry = value;
const unguarded = value.id;
if (value !== true) {
    const id: number = value.id;
    const badId: string = value.id;
}
const invalid: false | Entry = entry.id <= 1 || find();

interface SyntaxNode { pos: number; parent?: SyntaxNode; }
interface Token<T> extends SyntaxNode { kind: T; }
interface Metadata { docs: string; }
type EndToken = Token<"end"> & Metadata;
interface Item extends SyntaxNode { count: number; }
type HostNode = Item | EndToken;
declare const host: HostNode;
declare function lookup(): SyntaxNode | undefined;
const selected = lookup() || host;
const ok: number = selected.pos;
const badPos: string = selected.pos;
const missing = selected.count;
const alsoMissing = selected.docs;

declare const star: Token<"star"> | undefined;
const nextToken = star || entry.id === 0 || entry.id === 1;
const tokenOrFlag: Token<"star"> | boolean = nextToken;
const tokenOnly: Token<"star"> = nextToken;
const flagOnly: boolean = nextToken;
const definite: Entry = entry || selected.pos === 1;
