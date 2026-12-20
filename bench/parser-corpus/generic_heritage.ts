interface Base<T> { value: T }
interface Child<T> extends Base<T> { active?: boolean }
interface User extends Child<string> { id: number }
interface Box<T> { item: T }
interface Nested extends Base<Box<Box<number>>> {}
interface TupleBase<T> extends Base<[T, string]> {}

const user: User = { value: "site", id: 8 };
const nested: Nested = { value: { item: { item: 1 } } };
const tuple: TupleBase<number> = { value: [1, "one"] };
const tag = user.value;
