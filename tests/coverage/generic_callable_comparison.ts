function compare(
    generic: { invoke<T>(value: T): T },
    concrete: { invoke(value: string): string },
    constrained: { invoke<T extends number>(value: T): T },
    genericArray: { invoke<T>(value: T): T[] },
    concreteArray: { invoke(value: string): string[] },
    noParameters: { invoke(): string },
): boolean {
    const equal = generic === concrete;
    const relative = concrete < generic;
    const usesErasure = constrained === concrete;
    const nestedType = genericArray === concreteArray;
    const arityOverlap = generic === noParameters;
    return equal || relative || usesErasure || nestedType || arityOverlap;
}
