function incompatible(x: string): string;
function incompatible(x: number): number;
function incompatible(x: string): string { return x; }
function missing0(x: string): string;
const unrelated = 0;
function missing1(x: string): string;
function missing1(x: number): number;
function different(x: string): string { return x; }
declare function mixed(x: string): string;
function mixed(x: number): number;
function mixed(x: string | number): string | number { return x; }
function duplicate(x: string): string;
function duplicate(x: number): number { return x; }
function duplicate(x: string): string { return x; }
function initializer0(x = "x"): string;
function initializer0(x: string = ""): string { return x; }
function implicit0(x): string;
function implicit0(x: string): string { return x; }
function withoutResult(x: string);
function withoutResult(x: string): string { return x; }
