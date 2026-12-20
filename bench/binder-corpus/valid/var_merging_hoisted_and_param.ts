function mergeParam(x: number, y: string): number {
    var x: number = x + 1;
    {
        var x: number = x * 2;
        var y: string = y + "!";
        y;
    }
    return x;
}
mergeParam(3, "hi");
