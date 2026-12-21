declare namespace Inference { type NoInfer<T> = intrinsic; }
declare namespace Ordinary { type NoInfer<T> = T; }
declare function select<T>(initial: T, alternate: Inference.NoInfer<T>): T;
const kept: "home" = select("home", "home");
const overridden: "home" | "away" = select<"home" | "away">("home", "away");
declare function checkObject<T>(source: { key: T }, expected: Inference.NoInfer<{ key: T }>): T;
const chosen: number = checkObject({ key: 1 }, { key: 2 });
declare function apply<T>(value: T, callback: Inference.NoInfer<(input: T) => T>): T;
const called: number = apply(1, value => value);
declare function bound<T extends number = 1>(only: Inference.NoInfer<T>): T;
const inferredDefault: 1 = bound(1);
const explicitDefault: 2 = bound<2>(2);
function preserve<T>(value: Inference.NoInfer<T>): T { return value; }
function getter<T extends { key: number }>(value: Inference.NoInfer<T>): number { return value.key; }
const direct: Inference.NoInfer<{ key: number }> = { key: 3 };
const read: number = direct.key;
declare function ordinary<T>(initial: T, alternate: Ordinary.NoInfer<T>): T;
const union: "home" | "away" = ordinary("home", "away");
