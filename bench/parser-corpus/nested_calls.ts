function nc_id(x: number): number { return x; }
function nc_add(a: number, b: number): number { return a + b; }
function nc_mul(a: number, b: number): number { return a * b; }
function nc_tag(label: string, n: number): string { return label + n; }
const nc_v1: number = nc_add(nc_mul(nc_id(2), nc_add(3, 4)), nc_id(5));
const nc_v2: number = nc_mul(nc_add(1, nc_add(2, nc_add(3, 4))), nc_id(nc_mul(2, 3)));
const nc_v3: string = nc_tag("total=", nc_add(nc_v1, nc_v2) + nc_id(10));
const nc_v4: boolean = nc_add(nc_id(1), nc_id(2)) >= nc_mul(nc_id(1), nc_id(3));
nc_tag(nc_tag("k", nc_id(nc_add(1, 2))), nc_mul(nc_id(3), nc_add(4, 5)));
