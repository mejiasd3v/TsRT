namespace NamespaceRuntime {
    export const reopenedInAnotherFile: number = double(counter);

    export interface Summary {
        first: number;
        second: string;
    }
}

const reopenedNamespaceValue: number = NamespaceRuntime.reopenedInAnotherFile;
const reopenedNamespaceType: NamespaceRuntime.Summary = {
    first: NamespaceRuntime.Nested.first,
    second: NamespaceRuntime.Nested.second,
};
