declare namespace Inference { type NoInfer<T> = intrinsic; }
declare function select<T>(initial: T, alternate: Inference.NoInfer<T>): T;
const mismatched = select("home", "other");
declare function checkObject<T>(source: { key: T }, expected: Inference.NoInfer<{ key: T }>): T;
const badObject = checkObject({ key: 1 }, { key: "other" });
declare function ifAny<T>(only: Inference.NoInfer<T>): T;
const unknownValue = ifAny(1);
const wrongUnknown: number = unknownValue;
declare function bound<T extends number = 1>(only: Inference.NoInfer<T>): T;
const wrongDefault = bound(2);
const wrongExplicit = bound<2>(1);
const concrete: Inference.NoInfer<string> = 1;
