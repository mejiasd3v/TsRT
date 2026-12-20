// Leading file trivia
const /* name trivia */ first: number = 1;
/* block before fn */ function /* fn name */ triviaFn(
    /* p1 trivia */ alpha: number,
    // p2 trivia
    beta: string,
): number {
    /* nested block trivia */ {
        // var trivia
        var /* var name */ hoisted: number = alpha + 1;
        let /* let name */ local: string = beta;
        local;
    }
    return hoisted;
}
triviaFn(first, "ok");
