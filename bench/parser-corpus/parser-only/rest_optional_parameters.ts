function configure<T>(
    readonly?: string,
    ...items: T[]
): string {
    return readonly || "default";
}

declare function invoke(namespace?: string, ...args: number[]): void;

interface ParameterReader {
    push(...values: number[]): void;
    read(declare?: number): string;
}

type OptionalReader = { read?(mode?: string, ...values: number[]): string };
