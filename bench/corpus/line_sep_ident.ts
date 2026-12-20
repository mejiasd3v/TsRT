let alpha = 1 const beta = alpha function f() {
    return alpha;
}
class C {
    #field = 1;
    get() {
        return this.#field + this.#field ;
    }
}
