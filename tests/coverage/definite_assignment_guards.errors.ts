function guardedAssignment(): number {
    let count: number;
    if (typeof count === "number") {
        const refined: number = count;
        const wrong: string = count;
    } else {
        const stillUnassigned: number = count;
    }
    const afterJoin: number = count;

    let textOrCount: string | number;
    if (typeof textOrCount !== "number") {
        const fallback: string = textOrCount;
    }

    if (typeof declaredLater === "number") {
        const priorDeclaration: number = declaredLater;
    }
    let declaredLater: number;

    let formatted: { toString(): string };
    if (typeof formatted === "number") {
        const refined: number = formatted;
        const wrong: boolean = formatted;
        const text: string = formatted.toString();
    }

    let emptyShape: {};
    if (typeof emptyShape === "string") {
        const refined: string = emptyShape;
        const wrong: number = emptyShape;
    }
    return declaredLater;
}

interface Link { id?: number; }
function lookup(link: Link, table: Link[]) {
    let found: Link;
    return link && link.id && (found = table[link.id]) ? found : link;
}
function maybeLookup(link: Link | undefined, table: Link[]) {
    let found: Link;
    if (link && link.id && (found = table[link.id])) {
        const index: number = link.id;
        const wrong: number = found;
        return found;
    } else {
        return found;
    }
    const assigned: Link = found;
    const wrong: number = found;
}
