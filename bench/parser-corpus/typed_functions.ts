const tf_fwd: number = tf_scale(7, 3);
function tf_zero(): number { return 42; }
function tf_one(x: number): number { return x + 1; }
function tf_scale(value: number, factor: number): number {
    return value * factor;
}
function tf_label(prefix: string, count: number, ok: boolean): string {
    return prefix + count + ok;
}
function tf_check(a: number, b: number): boolean {
    return a >= b;
}
const tf_r0: number = tf_zero();
const tf_r1: number = tf_one(tf_r0);
const tf_r2: boolean = tf_check(tf_r1, tf_fwd);
const tf_r3: string = tf_label("res=", tf_r1, tf_r2);
