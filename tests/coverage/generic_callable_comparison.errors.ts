function compare(
    generic: { invoke<T>(value: T): T },
    returnsNumber: { invoke<T>(value: T): number },
    concrete: { invoke(value: string): string },
    usesNumber: { invoke<T>(fixed: number, value: T): T },
    usesBoolean: { invoke(fixed: boolean, value: number): number },
    nestedTag: { invoke<T>(value: T): { tag: "generic"; value: T } },
    concreteTag: { invoke(value: string): { tag: "concrete"; value: string } },
): boolean {
    const preservesReturn = returnsNumber === concrete;
    const preservesParameters = usesNumber < usesBoolean;
    const preservesNestedReturn = nestedTag === concreteTag;
    const assignment: { invoke<T>(value: T): T } = concrete;
    return preservesReturn || preservesParameters || preservesNestedReturn;
}
