function strictValue(value: undefined): undefined {
    type BuiltinIteratorReturn = intrinsic;
    const result: BuiltinIteratorReturn = value;
    const invalid: number = result;
    return result;
}
function wrongArity(value: undefined): undefined {
    type BuiltinIteratorReturn<T> = intrinsic;
    const result: BuiltinIteratorReturn<number> = value;
    return result;
}
