type Path = string & { readonly __pathBrand: number };
declare const path: Path;
const text: string = path;
const prefix: string = path.charAt(0);
const full: string = path + "/child";
const marker: number = path["__pathBrand"];
const converted: Path = "prepared" as Path;
const angled: Path = <Path>"prepared";
const convertedTag: number = converted.__pathBrand;
const angledText: string = angled;
declare const hidden: unknown;
const inspected: { ready: boolean } = hidden as { ready: boolean };
const boxed = { kind: "keep" } as { kind: "keep"; count: number };
const boxedKind: "keep" = boxed.kind;

interface Left {
    left: number;
    nested: { name: string };
    detail?: "ready" | "waiting";
}
interface Right {
    right: string;
    nested: { active: boolean };
    detail: "ready" | "done";
}
type Both = Left & Right;
const both: Both = {
    left: 1,
    right: "value",
    nested: { name: "test", active: true },
    detail: "ready",
};
const left: Left = both;
const right: Right = both;
const nested: { name: string; active: boolean } = both.nested;
const detail: "ready" = both.detail;

interface Derived extends Both { extra: boolean; }
declare const derived: Derived;
const checked: Both = derived;

type WithId<T> = T & { id: number };
declare function identify<T>(value: T): WithId<T>;
const named = identify({ value: "kept" });
const value: string = named.value;
const id: number = named.id;
declare function keep<T>(value: T & { id: number }): T;
const kept = keep({ id: 1, signal: true });
const signal: boolean = kept.signal;

declare const either: Path | number;
if (typeof either === "string") {
    const narrow: Path = either;
    const tag: number = either.__pathBrand;
}
const tagOrNumber: number = typeof either === "string" ? either.__pathBrand : either;
declare const select: boolean;
const selectedPath: Path = select ? converted : angled;
const choice: "left" | "right" = select ? "left" : "right";
let assigned: number;
select ? assigned = 1 : assigned = 2;
const initialized: number = assigned;

type ReadonlyAndWritable = { readonly item: number } & { item: number };
declare const mutable: ReadonlyAndWritable;
mutable.item = 2;
