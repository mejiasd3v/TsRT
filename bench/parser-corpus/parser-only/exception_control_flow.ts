function result(flag: boolean): number {
    try {
        if (flag) throw 1;
        return 2;
    } catch (fault: unknown) {
        if (typeof fault === "number") return fault;
        throw fault;
    } finally {
        const observed = flag;
    }
}
try {
    throw "second";
} catch {
    const recovered = true;
}
