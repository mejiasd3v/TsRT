"""Deterministic strict TypeScript workloads shared by both compiler harnesses."""

from __future__ import annotations

COMBINED_WORKLOADS = (
    "unions",
    "optional_members",
    "flow_narrowing",
    "generics",
    "combined_heldout_large",
)


def workload_chunk(profile: str, i: int) -> str:
    n = (i * 43 + 17) % 991 + 1
    k = (i * 29 + 11) % 509 + 1
    if profile == "unions":
        value = str(n) if i % 2 == 0 else f'"unit_{i}"'
        return f"""\
type U_Input_{i} = number | string;
type U_Result_{i} = string | boolean | number;
function u_retain_{i}(input: U_Input_{i}): U_Input_{i} {{
    const saved = input;
    return saved;
}}
function u_accept_{i}(input: U_Result_{i}): U_Result_{i} {{ return input; }}
const u_input_{i}: U_Input_{i} = {value};
const u_saved_{i} = u_retain_{i}(u_input_{i});
const u_flag_{i}: U_Result_{i} = u_accept_{i}(true);
const u_widened_{i}: U_Result_{i} = u_saved_{i};
const u_result_{i}: U_Result_{i} = u_accept_{i}(u_widened_{i});
"""
    if profile == "optional_members":
        return f"""\
interface O_Settings_{i} {{ id: number; level?: number; }}
function o_level_{i}(settings: O_Settings_{i}): number | undefined {{
    const level = settings.level;
    return level;
}}
function o_offset_{i}(settings: {{ id: number; offset?: number }}): number | undefined {{
    const offset = settings.offset;
    return offset;
}}
const o_full_{i}: O_Settings_{i} = {{ id: {n}, level: {k} }};
const o_sparse_{i}: O_Settings_{i} = {{ id: {k} }};
const o_level_read_{i} = o_level_{i}(o_sparse_{i});
const o_full_read_{i} = o_level_{i}(o_full_{i});
const o_offset_full_{i} = o_offset_{i}({{ id: {k}, offset: {n} }});
const o_result_{i}: number | undefined = o_offset_{i}({{ id: {n} }});
"""
    if profile == "flow_narrowing":
        return f"""\
function f_display_{i}(input: string | number): string {{
    if (typeof input === "string") {{
        const text = input;
        return text;
    }} else {{
        const amount = input;
        return "#" + (amount * {k});
    }}
}}
function f_adjust_{i}(input: number | undefined): number {{
    if (input === undefined) {{ return {n}; }}
    const present = input;
    return present + {k};
}}
const f_missing_{i} = f_adjust_{i}(undefined);
const f_text_{i} = f_display_{i}("id_{i}");
const f_result_{i}: string = f_display_{i}(f_adjust_{i}({n}));
"""
    if profile == "generics":
        return f"""\
interface G_Box_{i}<T> {{ value: T; }}
type G_Wrapped_{i}<T> = G_Box_{i}<T>;
function g_identity_{i}<T>(value: T): T {{ return value; }}
function g_measure_{i}(box: G_Wrapped_{i}<number>): number {{
    const amount = box.value;
    return amount * {k};
}}
const g_number_{i} = g_identity_{i}({n});
const g_label_{i} = g_identity_{i}("box_{i}");
const g_explicit_{i} = g_identity_{i}<string>(g_label_{i});
const g_box_{i}: G_Box_{i}<number> = {{ value: g_number_{i} }};
const g_result_{i}: number = g_measure_{i}(g_identity_{i}<G_Box_{i}<number>>(g_box_{i}));
"""
    if profile == "combined_heldout_large":
        value = ("", f", value: {k}", f', value: "sample_{i}"')[i % 3]
        return f"""\
type H_Value_{i} = number | string;
interface H_Reading_{i}<T> {{ series: number; value?: T; }}
type H_Packet_{i}<T> = H_Reading_{i}<T>;
function h_receive_{i}<T>(input: T): T {{ return input; }}
function h_report_{i}(packet: H_Packet_{i}<H_Value_{i}>): string {{
    const reading = packet.value;
    if (reading === undefined) {{ return "missing"; }}
    if (typeof reading === "number") {{
        const amount = reading;
        return "sample " + (amount + packet.series);
    }}
    const label = reading;
    return label;
}}
const h_packet_{i}: H_Reading_{i}<H_Value_{i}> = {{ series: {n}{value} }};
const h_received_{i} = h_receive_{i}(h_packet_{i});
const h_result_{i}: string = h_report_{i}(h_receive_{i}<H_Packet_{i}<H_Value_{i}>>(h_received_{i}));
"""
    raise ValueError(f"unknown combined profile: {profile!r}")


def generate_workload_bytes(profile: str) -> bytes:
    target_bytes = (1024 if profile == "combined_heldout_large" else 256) * 1024
    chunks: list[bytes] = []
    total = 0
    while total < target_bytes:
        chunk = workload_chunk(profile, len(chunks)).encode("ascii")
        chunks.append(chunk)
        total += len(chunk)
    return b"".join(chunks)


def mutate_tail(source: bytes) -> tuple[bytes, int]:
    """Change the final result's annotated type, keeping the feature-dependent RHS."""
    prefix, newline, last = source[:-1].rpartition(b"\n")
    name, colon, tail = last.partition(b": ")
    annotation, equals, value = tail.partition(b" = ")
    if not (
        source.endswith(b"\n") and newline and colon and annotation and equals
        and name.startswith(b"const ")
    ):
        raise ValueError("expected a final typed result declaration in combined workload")
    return prefix + newline + name + colon + b"boolean" + equals + value + b"\n", source.count(b"\n")
