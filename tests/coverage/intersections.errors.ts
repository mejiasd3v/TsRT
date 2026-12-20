type Path = string & { readonly __pathBrand: number };
declare const path: Path;
const unbranded: Path = "plain";
const wrongMarker: boolean = path.__pathBrand;
path.__pathBrand = 1;
path.length = 5;
const invalidBrand = 42 as Path;
const invalidAngle = <number>"text";
declare const tags: { shared: number; left: string };
const unrelated = tags as { shared: number; right: string };
const wrongLiteral = { item: "left" } as { item: "right" };
declare const select: boolean;
const wrongBranch: number = select ? 1 : "wrong";
const wrongChoice: "left" | "right" = select ? "left" : "other";
const branchExcess: { id: string } = select ? { id: "ok", extra: true } : { id: "ok" };

interface Left { left: number; }
interface Right { right: string; }
type Both = Left & Right;
declare const leftOnly: Left;
const missing: Both = leftOnly;
const excess: Both = { left: 1, right: "", extra: false };
const invalid: Both = { left: 1, right: 2 };

type Different = { payload: number } & { payload: string };
const impossible: Different = { payload: 1 };

type WithId<T> = T & { id: number };
declare function checked<T>(input: WithId<T>): T;
checked<{ label: string }>({ id: "bad", label: "ok" });
