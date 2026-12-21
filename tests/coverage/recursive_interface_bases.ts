interface Start {
    dependency: Joining;
    start: string;
    name?: string | number;
}
interface Additional {
    doc: boolean;
    name?: string | number;
}
interface Joining extends Start, Additional {
    name: string;
    leaf: number;
}
declare const planned: Joining;
const inherited: string = planned.start;
const note: boolean = planned.doc;
const next: Joining = planned.dependency;
const precise: string = planned.name;
const repeated: number = planned.dependency.dependency.leaf;

interface IndexedStart {
    dependency: IndexedJoining;
    [key: number]: number;
}
interface IndexedSide {
    docs: string;
    0: number;
}
interface IndexedJoining extends IndexedSide, IndexedStart {
    leaf: number;
}
declare const indexedValue: IndexedJoining;
const inheritedThroughIndexBase: string = indexedValue.dependency.docs;
const indexed: number = indexedValue.dependency[1];
const named: number = indexedValue[0];

interface EqualStart {
    common: EqualJoining;
    leaf: number;
}
interface EqualSide {
    common: EqualPeer;
    leaf: number;
}
interface EqualPeer {
    common: EqualPeer;
    leaf: number;
}
interface EqualJoining extends EqualStart, EqualSide {}
declare const equalValue: EqualJoining;
const deep: number = equalValue.common.common.leaf;
