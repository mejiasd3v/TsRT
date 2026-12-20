let count = 0;
scan: while (count < 4) {
    count++;
    if (count < 2) continue scan;
    break scan;
}
outer: inner: do {
    if (count === 2) break outer;
    continue inner;
} while (count < 4);
block: {
    if (count === 2) break block;
    count++;
}
declare: { break declare; }
