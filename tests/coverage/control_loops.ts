function total(limit: number, values: number[], record: { x: number; y: number }): number {
    let count = 0;
    for (let i = 0, j = 0; i < limit; ++i, j++) {
        const first = i;
        if (j === 1) continue;
        count += first;
        if (count > 100) break;
    }
    for (var k = 0; k < limit; k++) count += k;
    while (count < 12) {
        count++;
        if (count === 10) break;
    }
    do {
        --count;
        if (count > 5) continue;
        break;
    } while (count > 0);
    for (const value of values) count += value;
    for (const key in record) {
        const name: string = key;
        count++;
    }
    return count + k;
}

function select(flag: boolean, value: number | undefined): number {
    let count = 0;
    while (value === undefined) {
        if (flag) continue;
        return 0;
    }
    do {
        switch (value) {
            case 0:
                count++;
                continue;
            case 1:
                break;
            default:
                return value;
        }
        count--;
        if (count < 0) break;
    } while (flag);
    for (;;) {
        if (flag) break;
        switch (count) {
            case 1:
                break;
            default:
                return count;
        }
        if (count === 1) return count;
    }
    return value;
}
function once(): number {
    do {
        return 4;
    } while (false);
}
function forever(): number {
    for (;;) {}
}
interface Link {
    value: number;
    parent: Link | undefined;
}
function sumParents(start: Link | undefined): number {
    let count = 0;
    let node = start;
    while (node) {
        count += node.value;
        node = node.parent;
    }
    return count;
}
