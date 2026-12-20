interface Base {
  x: { a: number };
  y: number;
}
interface BadOverride extends Base {
  x: { a: string };
}
interface ForwardDerived extends ForwardBase {
  b: string;
}
interface ForwardBase {
  a: number;
}
const missingInherited: ForwardDerived = { b: "no" };
interface SelfCycle extends SelfCycle {
  k: number;
}
interface UnknownBase extends NoSuchBase {
  k: number;
}
type PrimBase = number;
interface NonObjBase extends PrimBase {
  k: number;
}
const badRead = missingInherited.nope;
