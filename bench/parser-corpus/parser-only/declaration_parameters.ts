function configure<T>(
    readonly?: string,
    fallback: number = 2,
    ...items: T[]
): number {
    return fallback;
}

function requiredAfterDefault(argument = "item", count: number): number {
    return count + argument.length;
}

declare function invoke(namespace?: string, ...args: number[]): void;

interface ParameterReader {
    push(...values: number[]): void;
    read(declare?: number): string;
}

type OptionalReader = { read?(mode?: string, ...values: number[]): string };
