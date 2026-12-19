function hasError(value: string) {
    return Error.isError(value);
}
const failed: boolean = hasError("no");
