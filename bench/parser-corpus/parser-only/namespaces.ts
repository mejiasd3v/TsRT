/* public */ namespace Workspace {
    export const version: number = 1;
    export interface Config<T> { value: T }
    export interface Chain<T> { add(key: string, value: T): this; }
    export type Name = string;
    export namespace Inner { export type V = number; }
    export declare function environment(flag: boolean): number;
    function localVersion(): number { return version; }
}

namespace Workspace {
    export function read(config: Workspace.Config<number>): Workspace.Inner.V {
        return config.value;
    }
}

namespace Workspace.Dotted. /* implicit export */ Deep {
    export interface Item extends Workspace.Config
        <string> { tag: Workspace.Name; }
}

declare namespace ForeignWorkspace {
    const value: number;
    export function use<U>(data: U): U;
    namespace Inner { interface Shape { enabled: boolean } }
}

const namespace = ForeignWorkspace.value;
namespace
Workspace.read({ value: 1 });

namespace readonly { export type Key = string; }
type Contextual = readonly.Key;

const receiver = this;
const namedProperty = { this: receiver };
