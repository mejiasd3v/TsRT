function gte_cmp(a: number, b: number): boolean { return a >= b; }
const gte_x: number = 12;
const gte_y: number = 8;
const gte_t1: boolean = gte_x>=gte_y;
const gte_t2: boolean = gte_x>gte_y;
const gte_t3: boolean = gte_x >= 12;
const gte_t4: boolean = gte_x > 11;
const gte_t5: boolean = (gte_x + 1) >= (gte_y * 2 - 3);
const gte_t6: boolean = (gte_x + 1) > (gte_y * 2 - 4);
const gte_t7: boolean = gte_cmp(gte_x, gte_y) === (gte_x/*c*/>=/*c*/gte_y);
const gte_t8: boolean = gte_cmp(10, 10) !== (gte_y > gte_x);
