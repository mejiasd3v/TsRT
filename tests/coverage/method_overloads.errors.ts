interface MethodOverloadErrors {
    read(value: string): string;
    read(value: number): number;
}
declare const methods: MethodOverloadErrors;
const invalid = methods.read(false);
const result: string = methods.read(3);

interface OptionalMethodOverloads {
    read?(value: string): string;
    read(value: number): number;
}
type OptionalSignatureOverloads = {
    read?(value: string): string;
    read(value: number): number;
};
