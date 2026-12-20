interface BaseNode { kind: string }
interface NodeArray<T> { first: T }
type Path = string & { __pathBrand: any };
type MutableNodeArray<T extends BaseNode> = NodeArray<T> & T[];
type Alongside<T extends BaseNode, U extends T = T> = T | U[] & { length: number };

interface Factory {
    new <T extends BaseNode, U extends T = T>(value: T): U & { ready: true };
    new?: number;
}
type Make<T = Path> = new (value: T) => T & { ready: true } | undefined;
type AbstractMake = abstract new <T extends BaseNode>(value: T) => T;
type Mixed = (new (path: Path) => Path) & { key: string } | AbstractMake;
type Collection = (new <T extends BaseNode = BaseNode>(value: T) => T)[];

declare function take<T extends BaseNode = BaseNode>(value: T): MutableNodeArray<T>;
