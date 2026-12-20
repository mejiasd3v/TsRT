var declaredOnlyVar: number;
let declaredOnlyLet: string;
function fn(x: number): number {
    var innerVar: boolean;
    let innerLet: number;
    return x;
}
fn(1);
