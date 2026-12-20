interface Word {
    tag: "word";
    text?: string;
}
type Count = { tag: "count"; count: number };
type Entry = Word | Count | null | undefined;
type Entries = | (Entry | boolean)[] | number[][];

function describe(entry: Entry): string | number {
    if (entry == null) return "missing";
    if (entry.tag === "count") {
        return entry.count;
    } // after block
    else if (typeof /* property */ entry.text === "string") {
        return entry.text;
    }
    if (entry.text !== undefined) return entry.text;
    return "empty";
}

const entries: Entries = [{ tag: "word" }, { tag: "count", count: 2 }, null, undefined];
