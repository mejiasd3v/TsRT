function outer(x: number, y: number): number {
    let local: number = x + y;
    function inner(x: number): number {
        const z: number = x * 2;
        function leaf(y: number): number {
            return y + z + local;
        }
        return leaf(x);
    }
    return inner(local);
}
outer(3, 4);
