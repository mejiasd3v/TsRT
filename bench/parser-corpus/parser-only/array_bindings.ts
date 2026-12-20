const entries: [string, number][] = [["first", 1], ["second", 2]];
const [newKey, newValue] = entries[0];
const [head, , tail = 3, ...rest] = [1, 2, 3, 4, 5];
const [[key, value], { name: [unpackedName] }] = [["a", 1], { name: ["b"] }];
const [last, ,] = [1, 2];
function first([entry]: [number]) { return entry; }
for (const [id, element] of entries) {
    const pair = { id, element };
}
