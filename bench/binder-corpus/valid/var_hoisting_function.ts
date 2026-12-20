let hoisted: string = "global";
function fn(a: number): number {
    {
        var hoisted: number = a + 1;
        let scoped: number = hoisted * 2;
        scoped;
    }
    return hoisted;
}
fn(5);
hoisted;
