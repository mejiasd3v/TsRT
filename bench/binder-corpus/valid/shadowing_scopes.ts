const x: number = 1;
let y: string = "outer";
{
    const x: string = "block1";
    let y: number = 2;
    x;
    y;
    {
        const x: boolean = true;
        x;
    }
}
function shadow(x: number, y: boolean): number {
    {
        let x: string = "inner";
        x;
    }
    y;
    return x;
}
shadow(x, true);
y;
