interface Item { id: number; tag: string; }
type ItemList = Item[];
const list: ItemList = [{ id: 1, tag: "a" }, "bad"];
const missing = list[0].nope;
const badId: string = list[0].id;
const badLen: string = list.length;
