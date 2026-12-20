interface Item { id: number; tag: string; }
type ItemList = Item[];
function pick(items: ItemList, idx: number): Item {
    return items[idx];
}
const first: Item = { id: 1, tag: "a" };
const list: ItemList = [first];
const chosen = pick(list, 0);
const id = chosen.id + list.length;
const label = chosen.tag;
