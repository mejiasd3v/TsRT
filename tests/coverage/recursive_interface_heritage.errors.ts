interface Leaf extends Root { tail: string; }
interface Root { children: Branch[]; read(): Branch; }
interface Value { value: number; }
interface Branch extends Leaf, Value { name: string; }
declare const leaf: Leaf;
const nested: number = leaf.children[0].children[1].value;
const inherited: string = leaf.read().tail;
const wrong: string = leaf.children[0].value;
type Tagged = (Leaf | Branch) & { readonly owner: string };
declare const tagged: Tagged;
const tagValue: number = tagged.read().value;
tagged.owner = "other";

interface Base extends Parent { family: string; }
interface Parent { child: Invalid; loop: First; }
interface Invalid extends Base { family: number; }
interface First extends Second {}
interface Second extends First {}
interface Self extends Self {}
