const c1: number = 1, c2: string = "two", c3: boolean = false;
let l1: number = 10, l2: number = l1 + c1;
var v1: number = 20, v2: string = c2 + l2, v3: boolean = !c3;
function pair(x: number, y: number): number {
    let p1: number = x + 1, p2: number = y + 2;
    return p1 + p2;
}
pair(v1, l2);
v2;
v3;
