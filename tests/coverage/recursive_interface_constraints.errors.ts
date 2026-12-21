interface Wrap<T> { root: T; }
type SyntaxRoot = Wrap<Input>;
type Input = Attributes | Other;
interface Other { kind: "other"; }
interface Attributes extends Base<Attribute> { kind: "attributes"; }
interface Base<T extends Member> { entries: T[]; }
type Member = Attribute | Accessor;
interface Attribute { kind: "attribute"; name: string; }
interface Accessor {
    kind: "accessor";
    parent: Other | ObjectLiteral;
    target: Target;
}
type Target = Other | ObjectLiteral;
interface ObjectLiteral extends Base<Member> { kind: "literal"; }
declare const obj: ObjectLiteral;
declare const attr: Attribute;
const child: Accessor = { kind: "accessor", parent: obj, target: obj };
const nested: ObjectLiteral = { kind: "literal", entries: [child, attr] };
function read(a: Accessor) {
    const parent = a.parent;
    if (parent.kind === "literal") {
        const bad: number = parent.entries[0].kind;
    }
    const target = a.target;
    if (target.kind === "literal") {
        const member: Member = target.entries[0];
        return member;
    }
    return attr;
}
const fromCall: Member = read(child);
const failedCall: string = read(child);
const badTarget: Target = {kind: "literal"};
const badParent: Accessor = { kind: "accessor", parent: attr, target: obj };
const failed: string = nested.entries[0];
interface Invalid extends Base<Other> {}
