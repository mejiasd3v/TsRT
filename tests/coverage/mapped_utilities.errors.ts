type LocalPartial<T> = {
    [P in keyof T]?: T[P];
};
type LocalRequired<T> = {
    [P in keyof T]-?: T[P];
};
type LocalReadonly<T> = {
    readonly [P in keyof T]: T[P];
};
type LocalPick<T, K extends keyof T> = {
    [P in K]: T[P];
};
type LocalRecord<K extends keyof any, T> = {
    [P in K]: T;
};
type LocalWritable<T> = { -readonly [P in keyof T]: T[P] };
type LocalKeys<K extends keyof any> = { [P in K]: P };
type LocalMutableOptional<T> = { -readonly [P in keyof T]+?: T[P] };
interface MappedState {
    readonly id: number;
    description?: string;
    "display-name": boolean;
    4: number;
}
const partial: LocalPartial<MappedState> = { id: 1 };
partial.id = 2;
const optional: string = partial.description;
const missing: LocalRequired<MappedState> = { id: 1, "display-name": true, 4: 2 };
const fixed: LocalReadonly<MappedState> = { id: 1, "display-name": true, 4: 2 };
fixed["display-name"] = false;
const selected: LocalPick<MappedState, "id" | 4> = { id: 1, 4: 2 };
selected.id = 2;
type WrongKey = LocalPick<MappedState, "missing">;
const keyConstraint: LocalRecord<false, number> = {};
const wrongShort: LocalRecord<"a" | "b", boolean> = { a: true };
const wrongValue: LocalRecord<16, boolean> = { "16": "wrong" };
const wrongKeyNumber: keyof LocalRecord<16, boolean> = "16";
const wrongKeyString: keyof LocalRecord<"16", boolean> = 16;
const wrongKeyValue: LocalKeys<"text" | 16> = { text: "wrong", 16: 16 };
type InvalidMappedKey = { [P in boolean]: number };

const requiredDelete: LocalRequired<MappedState> = { id: 1, description: "ready", "display-name": true, 4: 2 };
delete requiredDelete.description;
const readonlyDelete: LocalReadonly<MappedState> = {id: 1, "display-name": true, 4: 2};
delete readonlyDelete.description;
