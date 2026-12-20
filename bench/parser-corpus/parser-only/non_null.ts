const value: { child: { key: number } | null } | null = { child: { key: 1 } };
const direct = value!.child!.key;
const chain = [value!][0]!.child!.key;
const call = ((n: number | null) => n!)!(direct);
const numberLength = 1!.toString();
let target: number | undefined = 0;
target! = chain;
target!++;
(target as number)! = target!;
