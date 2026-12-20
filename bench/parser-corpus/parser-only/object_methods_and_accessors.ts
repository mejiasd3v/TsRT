const dynamic = "dynamic";
let stored = 1;
const api = {
    write(s: string): void { s; },
    get value(): number { return stored; },
    set value(next: number) { stored = next; },
    get(): number { return this.value; },
    set(value: number): void { this.value = value; },
    async(): number { return 1; },
    optional(value?: number): number { return value ?? 0; },
    async result<T>(item: T): Promise<T> { return item; },
    *steps(): Generator<number> { return 2; },
    "quoted method"<T>(value: T): T { return value; },
    42(index: number = 1): number { return index; },
    [dynamic](...values: number[]): number { return values[0]; },
    if(): string { return "keyword"; },
};
