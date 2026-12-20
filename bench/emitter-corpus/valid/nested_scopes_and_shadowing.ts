let ns_x: number = 1;
var ns_hoisted: number = 2;
const ns_top: string = "top";
{
    let ns_x: string = "inner";
    const ns_only: boolean = true;
    var ns_inner_var: number = 3;
    const ns_use: string = ns_x + ns_only;
}
function ns_fn(ns_x: boolean): boolean {
    const ns_top: number = 10;
    return ns_x && (ns_top > 5);
}
function ns_other(ns_x: number): number {
    return ns_x + ns_inner_var;
}
const ns_res: number = ns_other(ns_x) + ns_hoisted;
const ns_flag: boolean = ns_fn(true);
