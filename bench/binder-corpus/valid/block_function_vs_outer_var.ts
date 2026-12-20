var helper: number = 10;
{
    function helper(a: number): number {
        return a + 1;
    }
    helper(2);
}
function outer(x: number): number {
    {
        function outer(): number {
            return 99;
        }
        outer();
    }
    return x + helper;
}
outer(1);
