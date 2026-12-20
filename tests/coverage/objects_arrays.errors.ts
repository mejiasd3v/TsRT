interface Point { x: number; y: number; }
const badMissing: Point = { x: 1 };
const badPropType: Point = { x: "no", y: 2 };
const badExcess: Point = { x: 1, y: 2, z: 3 };
const badRead = badPropType.z;
function getX(p: Point): number { return p.x; }
const badArg = getX({ x: 1 });
const x = "bad";
const badShort: Point = { x, y: 2 };
const badRef: MissingType = { x: 1 };
