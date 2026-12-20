const target = { flag: true };
let count = 0;
for (let key in target) {
    const test = (item: string) => item in target;
    if (test(key)) continue;
    count += 1;
}
for (const { start: value } of [{ start: 2 }]) {
    const read = (x: number) => (count += x, value);
    count += read(value);
}
for (let callback = function (item: string) { return item in target; }; count < 3; count++) {
    callback("flag");
}
for (let use = count ? "flag" in target : false; use; use = false) {
    ++count;
}
while (count < 4) {
    const value = + ++count;
    if (!value) break;
}
do {
    count--;
} while (count > 0);
