const topVal: number = 100;
function compute(a: number, b: number): number {
    const base: number = a + b;
    {
        let scaled: number = base * 2;
        const offset: number = scaled + topVal;
        {
            let deep: number = offset - 1;
            deep;
        }
        offset;
    }
    {
        let scaled: string = "second";
        scaled;
    }
    return base;
}
compute(1, 2);
