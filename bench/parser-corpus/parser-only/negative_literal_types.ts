interface Entry {
    start: -1;
    end: -1 | number;
}
type Signed = -0 | -0xFF | -1.25 | -1e2;
type SignedBig = -123n;
declare function take<T>(): T;
const signed = take<-1>();
