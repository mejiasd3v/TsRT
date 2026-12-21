exit: for (const value of [1, 2]) {
    repeat: do {
        switch (value) {
            case 1:
                continue exit;
            case 2:
                break repeat;
        }
    } while (false);
    break exit;
}
outer: {
    inner: while (true) {
        break outer;
    }
}
