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
const incomplete: LocalPartial<MappedState> = {};
const partial: LocalPartial<MappedState> = { id: 1 };
const description: string | undefined = partial.description;
const required: LocalRequired<MappedState> = { id: 1, description: "ready", "display-name": true, 4: 2 };
const fixed: LocalReadonly<MappedState> = required;
const ready: boolean = fixed["display-name"];
const selected: LocalPick<MappedState, "id" | 4> = { id: 1, "4": 2 };
const selectedId: number = selected.id;
const record: LocalRecord<"text" | "number" | 16, boolean> = { text: true, number: false, "16": true };
const value: boolean = record[16];
const keys: LocalKeys<"text" | "string" | 16> = { text: "text", string: "string", 16: 16 };
const key: keyof LocalRecord<"number" | 16, boolean> = "number";
const writable: LocalWritable<MappedState> = { id: 1, "display-name": true, 4: 2 };
writable.id = 2;
const editable: LocalMutableOptional<MappedState> = {};
editable.id = 5;

const deletable: LocalPartial<MappedState> = { "display-name": true };
delete deletable["display-name"];
