"""Deterministic valid workload generators for TsRT's structural coverage suite.

Covers interfaces, type aliases, inline object type literals, array types (including
named and multidimensional), object literals (including shorthand and trailing commas),
array literals, nested combinations, element access, property reads, `.length`, and
contextual `type` identifier usage inside function scopes.

All profiles stay strictly inside the planned TsRT structural subset (no generics,
optional `?`, unions, spreads, destructuring, computed/literal keys, methods, loops,
conditionals, or assignments), use unique global prefixes with no collisions, and pass
pinned strict `tsc 7.1.2` with zero diagnostics.
"""

from __future__ import annotations

STRUCTURAL_WORKLOADS: tuple[str, ...] = (
    "object_literals",
    "typed_arrays",
    "interfaces_aliases",
    "nested_points",
    "structural_heldout_large",
)

STRUCTURAL_SIZES: dict[str, int] = {
    "object_literals": 256 * 1024,
    "typed_arrays": 256 * 1024,
    "interfaces_aliases": 256 * 1024,
    "nested_points": 256 * 1024,
    "structural_heldout_large": 1024 * 1024,
}


def generate_structural_workload_bytes(profile: str) -> bytes:
    """Deterministically generate valid ASCII structural emitter workloads."""
    if profile not in STRUCTURAL_SIZES:
        raise ValueError(f"unknown structural profile: {profile!r}")
    target_bytes = STRUCTURAL_SIZES[profile]
    chunks: list[bytes] = []
    total = 0
    i = 0

    while total < target_bytes:
        n1 = (i * 43 + 17) % 991 + 1
        n2 = (i * 29 + 11) % 509 + 1
        n3 = (i * 19 + 5) % 131 + 1
        n4 = (i * 13 + 3) % 89 + 1
        b = "true" if (i % 2 == 0) else "false"
        alt = i % 3

        if profile == "object_literals":
            if alt == 0:
                text = (
                    f"const ol_x_{i}: number = {n1};\n"
                    f"const ol_y_{i}: number = {n2};\n"
                    f"const ol_tag_{i}: string = \"ol_{i}\";\n"
                    f"const ol_a_{i} = {{ x: ol_x_{i}, y: ol_y_{i}, tag: ol_tag_{i}, ok: {b}, }};\n"
                    f"const ol_sh_{i} = {{ ol_x_{i}, ol_y_{i}, meta: {{ n: {n3}, active: {b} }} }};\n"
                    f"const ol_sum_{i}: number = ol_a_{i}.x + ol_sh_{i}.ol_y_{i} + ol_sh_{i}.meta.n;\n"
                    f"const ol_out_{i}: string = ol_a_{i}.tag + \":\" + ol_sum_{i} + \":\" + ol_a_{i}.ok;\n"
                )
            elif alt == 1:
                text = (
                    f"const ol_w_{i} = {n2};\n"
                    f"const ol_h_{i} = {n3};\n"
                    f"const ol_box_{i} = {{\n"
                    f"    ol_w_{i},\n"
                    f"    ol_h_{i},\n"
                    f"    label: \"b_{i}\",\n"
                    f"    nested: {{ dx: {n4}, dy: {n1}, }},\n"
                    f"}};\n"
                    f"const ol_area_{i}: number = ol_box_{i}.ol_w_{i} * ol_box_{i}.ol_h_{i} + ol_box_{i}.nested.dx;\n"
                    f"const ol_desc_{i}: string = ol_box_{i}.label + \"=\" + ol_area_{i};\n"
                )
            else:
                text = (
                    f"const ol_k_{i}: number = {n4} + {n1};\n"
                    f"const ol_v_{i}: string = \"k_{i}\";\n"
                    f"const ol_rec_{i} = {{ ol_k_{i}, ol_v_{i}, inner: {{ flag: {b}, score: {n2} * 2, }}, }};\n"
                    f"const ol_p_{i}: number = ol_rec_{i}.ol_k_{i} + ol_rec_{i}.inner.score;\n"
                    f"const ol_q_{i}: boolean = ol_rec_{i}.inner.flag && (ol_p_{i} > {n3});\n"
                    f"const ol_r_{i}: string = ol_rec_{i}.ol_v_{i} + \"_\" + ol_p_{i} + \"_\" + ol_q_{i};\n"
                )
        elif profile == "typed_arrays":
            if alt == 0:
                text = (
                    f"const ta_nums_{i}: number[] = [{n1}, {n2}, {n3}, {n4},];\n"
                    f"const ta_tags_{i}: string[] = [\"t{i}_a\", \"t{i}_b\"];\n"
                    f"const ta_mat_{i}: number[][] = [[{n1}, {n2}], [{n3}, {n4},],];\n"
                    f"const ta_val_{i}: number = ta_nums_{i}[0] + ta_nums_{i}[2] + ta_mat_{i}[1][0];\n"
                    f"const ta_len_{i}: number = ta_nums_{i}.length + ta_mat_{i}.length + ta_mat_{i}[0].length;\n"
                    f"const ta_out_{i}: string = ta_tags_{i}[0] + \":\" + (ta_val_{i} + ta_len_{i});\n"
                )
            elif alt == 1:
                text = (
                    f"const ta_flags_{i}: boolean[] = [{b}, !{b}, {b}];\n"
                    f"const ta_row_{i}: number[] = [{n2}, {n3} + {n4}, {n1} * 2];\n"
                    f"const ta_grid_{i}: number[][] = [\n"
                    f"    ta_row_{i},\n"
                    f"    [{n4}, {n1}, {n2},],\n"
                    f"];\n"
                    f"const ta_sum_{i}: number = ta_grid_{i}[0][1] + ta_grid_{i}[1][2] + ta_grid_{i}.length;\n"
                    f"const ta_ok_{i}: boolean = ta_flags_{i}[0] && (ta_sum_{i} >= {n3});\n"
                    f"const ta_s_{i}: string = \"g{i}=\" + ta_sum_{i} + \":\" + ta_ok_{i};\n"
                )
            else:
                text = (
                    f"const ta_base_{i}: number = {n1} + {n4};\n"
                    f"const ta_xs_{i}: number[] = [ta_base_{i}, {n2}, {n3}];\n"
                    f"const ta_ys_{i}: number[] = [{n4}, ta_base_{i} * 2, {n1},];\n"
                    f"const ta_pairs_{i}: number[][] = [ta_xs_{i}, ta_ys_{i}];\n"
                    f"const ta_pick_{i}: number = ta_pairs_{i}[0][0] + ta_pairs_{i}[1][1] + ta_xs_{i}.length;\n"
                    f"const ta_msg_{i}: string = \"p{i}:\" + ta_pick_{i};\n"
                )
        elif profile == "interfaces_aliases":
            if alt == 0:
                text = (
                    f"interface IA_Vec_{i} {{ x: number; y: number; }}\n"
                    f"type IA_VecAlias_{i} = IA_Vec_{i};\n"
                    f"type IA_Label_{i} = string;\n"
                    f"type IA_Row_{i} = {{ id: number, label: IA_Label_{i}, ok: boolean, }};\n"
                    f"function ia_dot_{i}(a: {{ x: number; y: number }}, b: IA_VecAlias_{i}): number {{\n"
                    f"    return a.x * b.x + a.y * b.y;\n"
                    f"}}\n"
                    f"const ia_v1_{i}: IA_Vec_{i} = {{ x: {n1}, y: {n2} }};\n"
                    f"const ia_v2_{i}: {{ x: number; y: number }} = {{ x: {n3}, y: {n4} }};\n"
                    f"const ia_r_{i}: IA_Row_{i} = {{ id: {i}, label: \"ia_{i}\", ok: {b} }};\n"
                    f"const ia_d_{i}: number = ia_dot_{i}(ia_v1_{i}, ia_v2_{i}) + ia_r_{i}.id;\n"
                )
            elif alt == 1:
                text = (
                    f"interface IA_Item_{i} {{\n"
                    f"    code: number\n"
                    f"    weight: number\n"
                    f"}}\n"
                    f"type IA_Items_{i} = IA_Item_{i}[];\n"
                    f"function ia_score_{i}(it: {{ code: number; weight: number }}, bias: number): number {{\n"
                    f"    const type = it.code + bias;\n"
                    f"    return type * it.weight;\n"
                    f"}}\n"
                    f"const ia_it_{i}: IA_Item_{i} = {{ code: {n1}, weight: {n3} }};\n"
                    f"const ia_list_{i}: IA_Items_{i} = [ia_it_{i}, {{ code: {n2}, weight: {n4} }},];\n"
                    f"const ia_tot_{i}: number = ia_score_{i}(ia_list_{i}[0], {n4}) + ia_list_{i}.length;\n"
                )
            else:
                text = (
                    f"type IA_Num_{i} = number;\n"
                    f"type IA_Pair_{i} = {{ left: IA_Num_{i}; right: IA_Num_{i} }};\n"
                    f"interface IA_Frame_{i} {{ pair: IA_Pair_{i}, tag: string }}\n"
                    f"function ia_span_{i}(p: {{ left: number; right: number }}): number {{ return p.right + p.left; }}\n"
                    f"const ia_f_{i}: IA_Frame_{i} = {{ pair: {{ left: {n1}, right: {n2}, }}, tag: \"f_{i}\" }};\n"
                    f"const ia_out_{i}: string = ia_f_{i}.tag + \"=\" + ia_span_{i}(ia_f_{i}.pair);\n"
                )
        elif profile == "nested_points":
            if alt == 0:
                text = (
                    f"interface NP_Pt_{i} {{ x: number; y: number; }}\n"
                    f"type NP_Pts_{i} = NP_Pt_{i}[];\n"
                    f"type NP_Grid_{i} = NP_Pt_{i}[][];\n"
                    f"function np_add_{i}(a: NP_Pt_{i}, b: NP_Pt_{i}): NP_Pt_{i} {{\n"
                    f"    const x = a.x + b.x;\n"
                    f"    const y = a.y + b.y;\n"
                    f"    return {{ x, y }};\n"
                    f"}}\n"
                    f"function np_fold_{i}(ps: NP_Pts_{i}): number {{\n"
                    f"    return ps[0].x + ps[1].y + ps.length;\n"
                    f"}}\n"
                    f"const np_p0_{i}: NP_Pt_{i} = {{ x: {n1}, y: {n2} }};\n"
                    f"const np_p1_{i}: NP_Pt_{i} = np_add_{i}(np_p0_{i}, {{ x: {n3}, y: {n4}, }});\n"
                    f"const np_g_{i}: NP_Grid_{i} = [[np_p0_{i}, np_p1_{i}], [{{ x: {n4}, y: {n1} }}, np_p0_{i},],];\n"
                    f"const np_r_{i}: number = np_fold_{i}(np_g_{i}[0]) + np_g_{i}[1][0].x + np_g_{i}.length;\n"
                )
            elif alt == 1:
                text = (
                    f"type NP_Coord_{i} = {{ x: number, y: number }};\n"
                    f"interface NP_Seg_{i} {{ start: NP_Coord_{i}; end: NP_Coord_{i}; }}\n"
                    f"function np_len_{i}(s: NP_Seg_{i}): number {{ return (s.end.x - s.start.x) + (s.end.y - s.start.y); }}\n"
                    f"function np_segs_{i}(a: NP_Coord_{i}, b: NP_Coord_{i}): NP_Seg_{i}[] {{\n"
                    f"    return [{{ start: a, end: b }}, {{ start: b, end: a, }}];\n"
                    f"}}\n"
                    f"const np_s_{i}: NP_Seg_{i}[] = np_segs_{i}({{ x: {n1}, y: {n3} }}, {{ x: {n2}, y: {n4} }});\n"
                    f"const np_v_{i}: number = np_len_{i}(np_s_{i}[0]) + np_s_{i}.length + np_s_{i}[1].start.y;\n"
                )
            else:
                text = (
                    f"interface NP_Node_{i} {{ x: number; y: number }}\n"
                    f"type NP_Path_{i} = {{ name: string; pts: NP_Node_{i}[] }};\n"
                    f"function np_head_{i}(path: NP_Path_{i}): number {{\n"
                    f"    return path.pts[0].x + path.pts[0].y + path.pts.length;\n"
                    f"}}\n"
                    f"const np_pt_{i}: NP_Node_{i} = {{ x: {n2}, y: {n4} }};\n"
                    f"const np_path_{i}: NP_Path_{i} = {{ name: \"p{i}\", pts: [np_pt_{i}, {{ x: {n1}, y: {n3} }}] }};\n"
                    f"const np_out_{i}: string = np_path_{i}.name + \":\" + np_head_{i}(np_path_{i});\n"
                )
        else:
            # structural_heldout_large: distinct templates, prefixes, and prime moduli.
            h1 = (i * 59 + 31) % 4099 + 1
            h2 = (i * 47 + 19) % 1031 + 1
            h3 = (i * 31 + 13) % 257 + 1
            h4 = (i * 17 + 7) % 67 + 1
            branch = i % 5
            if branch == 0:
                text = (
                    f"// heldout object shorthand {i}\n"
                    f"const sh_u_{i}: number = {h1};\n"
                    f"const sh_v_{i}: number = {h2};\n"
                    f"const sh_obj_{i} = {{ sh_u_{i}, sh_v_{i}, extra: {{ tag: \"ho_{i}\", ok: {b}, }} }};\n"
                    f"const sh_sum_{i}: number = sh_obj_{i}.sh_u_{i} + sh_obj_{i}.sh_v_{i} + {h3};\n"
                    f"const sh_txt_{i}: string = sh_obj_{i}.extra.tag + \"=\" + sh_sum_{i};\n"
                )
            elif branch == 1:
                text = (
                    f"/* heldout array matrix {i} */\n"
                    f"const sh_row_{i}: number[] = [{h1}, {h2}, {h3},];\n"
                    f"const sh_cube_{i}: number[][] = [sh_row_{i}, [{h4}, {h1} + {h3}, {h2}]];\n"
                    f"const sh_idx_{i}: number = sh_cube_{i}[0][2] + sh_cube_{i}[1][0] + sh_cube_{i}.length + sh_row_{i}.length;\n"
                    f"const sh_cmp_{i}: boolean = sh_idx_{i} > {h4};\n"
                )
            elif branch == 2:
                text = (
                    f"interface SH_Spec_{i} {{\n"
                    f"    alpha: number,\n"
                    f"    beta: number\n"
                    f"}}\n"
                    f"type SH_SpecRef_{i} = SH_Spec_{i};\n"
                    f"function sh_eval_{i}(s: {{ alpha: number; beta: number }}): number {{ return s.alpha * 2 + s.beta; }}\n"
                    f"const sh_sp_{i}: SH_SpecRef_{i} = {{ alpha: {h1}, beta: {h2}, }};\n"
                    f"const sh_ev_{i}: number = sh_eval_{i}(sh_sp_{i}) + {h3};\n"
                )
            elif branch == 3:
                text = (
                    f"/* polygon {i} */\n"
                    f"interface SH_P_{i} {{ x: number; y: number; }}\n"
                    f"type SH_Poly_{i} = SH_P_{i}[][];\n"
                    f"function sh_metric_{i}(pg: SH_Poly_{i}): number {{\n"
                    f"    const p0 = pg[0][0];\n"
                    f"    const p1 = pg[0][1];\n"
                    f"    return p0.x + p1.y + pg.length + pg[0].length;\n"
                    f"}}\n"
                    f"const sh_pg_{i}: SH_Poly_{i} = [[{{ x: {h1}, y: {h2} }}, {{ x: {h3}, y: {h4} }},]];\n"
                    f"const sh_pm_{i}: number = sh_metric_{i}(sh_pg_{i});\n"
                )
            else:
                text = (
                    f"type SH_Alias_{i} = {{ count: number; name: string }};\n"
                    f"function sh_ctx_{i}(rec: SH_Alias_{i}, k: number): string {{\n"
                    f"    const type = rec.count + k;\n"
                    f"    const box = {{ type, label: rec.name, }};\n"
                    f"    return box.label + \":\" + box.type;\n"
                    f"}}\n"
                    f"const sh_rec_{i}: SH_Alias_{i} = {{ count: {h2}, name: \"s{i}\" }};\n"
                    f"const sh_cs_{i}: string = sh_ctx_{i}(sh_rec_{i}, {h4}); // done\n"
                )

        raw = text.encode("ascii")
        chunks.append(raw)
        total += len(raw)
        i += 1

    return b"".join(chunks)
