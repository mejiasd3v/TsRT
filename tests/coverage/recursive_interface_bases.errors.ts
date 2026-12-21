interface Start {
    dependency: Joining;
    name: string;
}
interface Additional {
    name: number;
    docs: string;
}
interface Joining extends Start, Additional {
    leaf: number;
}
declare const joined: Joining;
const wrongMember: number = joined.name;
const wrongLate: number = joined.dependency.docs;
interface Cyclic extends Adjacent, Additional {}
interface Adjacent extends Cyclic {}

interface UnequalStart {
    dependency: UnequalJoining;
    shared: UnequalJoining;
}
interface UnequalSide {
    shared: UnequalStart;
}
interface UnequalJoining extends UnequalStart, UnequalSide {
    leaf: number;
}

declare const unequalValue: UnequalJoining;
const leaf: number = unequalValue.shared.leaf;

interface First {
    link: Composite;
    readonly state: boolean;
}
interface Second {
    state: boolean;
}
interface Composite extends Second, First {}
