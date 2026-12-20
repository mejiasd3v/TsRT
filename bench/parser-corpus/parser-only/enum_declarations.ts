const enum FileFlags {
    None,
    Embedded = 1 << 2,
    Combined = Embedded | 1,
}

declare enum ExternalStatus {
    Ready = 1,
    Closed,
}

namespace FlagNamespace {
    export const enum Kind { One, Two }
}

enum OutputLabel {
    Short = "s",
    "Long Name" = "l",
}
