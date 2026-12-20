const source = { packageJsonContent: "{}", packageId: "pkg" };
let packageJsonContent: string;
let packageId: string;
({ packageJsonContent, packageId } = source);
let value: number, done: boolean;
const iterator = [{ value: 1, done: false }, { value: 2, done: true }];
for (let index = 0; index < iterator.length; { value, done } = iterator[index++]) {
    const item = iterator[index];
}
const target = { key: 0 };
({ value: target.key } = iterator[0]);
