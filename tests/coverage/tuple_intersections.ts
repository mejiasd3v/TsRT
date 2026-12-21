interface Entry { tag: string; }
interface Leaf extends Entry { value: number; }
interface Entries<T> {
    readonly [index: number]: T;
    readonly length: number;
    pos: number;
}
type Call = { args: Entries<Entry> } & { args: [Leaf] };
declare const call: Call;
declare const index: number;
const size: 1 = call.args.length;
const start: number = call.args.pos;
const first: Leaf = call.args[0];
const slot: Call["args"][0] = call.args["0"];
const dynamic: Leaf = call.args[index];
const later: Call["args"][number] = call.args[1];
call.args[0] = first;
call.args[index] = later;
call.args.length = 1;
type Pair<T> = [T, number] & { 0: "ok"; length: 2 };
const pair: Pair<string> = ["ok", 4];
const [label, count] = pair;
const exact: "ok" = label;
const second: number = count;
declare const impossible: [string] & [string, number];
const empty: never = impossible;
declare const left: [Leaf] & Entry[];
declare const right: Entry[] & [Leaf];
declare const entry: Entry;
left.push(entry);
right.push(entry);
const narrow: Leaf | undefined = left.pop();
const wide: Entry | undefined = right.pop();
