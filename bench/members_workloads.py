"""Deterministic tuple, method, and generic-base workloads for both harnesses."""

from __future__ import annotations

MEMBERS_WORKLOADS = (
    "tuples",
    "methods",
    "generic_bases",
    "method_base_chain",
    "members_heldout_large",
)


def workload_chunk(profile: str, i: int) -> str:
    count = (i * 43 + 17) % 991 + 1
    step = (i * 29 + 11) % 509 + 1
    if profile == "tuples":
        active = "true" if i % 2 == 0 else "false"
        return f"""\
type T_Row_{i} = [number, string, boolean];
function t_shift_{i}(row: T_Row_{i}): T_Row_{i} {{
    const count = row[0];
    const label = row[1];
    const active = row[2];
    return [count + {step}, label, active];
}}
const t_input_{i}: T_Row_{i} = [{count}, "row_{i}", {active}];
const t_mapped_{i} = t_shift_{i}(t_input_{i});
const t_result_{i}: T_Row_{i} = [t_mapped_{i}[0], t_mapped_{i}[1], t_mapped_{i}[2]];
"""
    if profile == "methods":
        return f"""\
interface M_Source_{i} {{ measure(input: number): number; name(count: number): string; }}
type M_Printer_{i} = {{ print(label: string, count: number): string; }};
function m_render_{i}(src: M_Source_{i}, out: {{ print(label: string, count: number): string }}, value: number): string {{
    const count = src.measure(value);
    const label = src.name(count);
    const result = out.print(label, count + {step});
    return result;
}}
function m_log_{i}(src: M_Source_{i}, out: M_Printer_{i}): void {{
    const line = m_render_{i}(src, out, {count});
    const m_result_{i}: string = out.print(line, {step});
}}
"""
    if profile == "generic_bases":
        return f"""\
interface B_Base_{i}<T> {{ value: T; stamp: number; }}
interface B_Child_{i}<T> extends B_Base_{i}<T> {{ revision: number; }}
interface B_User_{i} extends B_Base_{i}<string> {{ userId: number; }}
function b_base_{i}(child: B_Child_{i}<number>): B_Base_{i}<number> {{ return child; }}
const b_user_{i}: B_User_{i} = {{ value: "user_{i}", stamp: {count}, userId: {step} }};
const b_child_{i}: B_Child_{i}<number> = {{ value: {step}, stamp: {count}, revision: {i} }};
const b_widened_{i} = b_base_{i}(b_child_{i});
const b_total_{i}: number = b_widened_{i}.value + b_widened_{i}.stamp;
const b_result_{i}: string = b_user_{i}.value;
"""
    if profile == "method_base_chain":
        return f"""\
interface C_Input_{i}<T> {{ seed: T; read(input: T): [T, number]; }}
interface C_Stage_{i}<T> extends C_Input_{i}<T> {{ describe(value: [T, number]): string; }}
interface C_Offset_{i}<T> extends C_Stage_{i}<T> {{ offset: number; }}
interface C_Text_{i} extends C_Offset_{i}<string> {{ sequence: number; }}
function c_adjust_{i}(decoder: C_Text_{i}): [string, number] {{
    const pair = decoder.read(decoder.seed);
    const label = decoder.describe(pair);
    return [label, pair[1] + decoder.offset + {step}];
}}
function c_verify_{i}(decoder: C_Text_{i}): void {{
    const pair = decoder.read(c_adjust_{i}(decoder)[0]);
    const c_result_{i}: string = pair[0];
}}
"""
    if profile == "members_heldout_large":
        return f"""\
interface H_Source_{i}<T> {{ packet: [T, number]; }}
interface H_Transformer_{i}<T> extends H_Source_{i}<T> {{ transform(input: [T, number]): [number, T]; }}
interface H_Active_{i} extends H_Transformer_{i}<string> {{ factor: number; }}
function h_collect_{i}(service: H_Active_{i}): [number, string] {{
    const readings = service.packet;
    const count = readings[1];
    const reply = service.transform([readings[0], count * {step}]);
    const adjusted = reply[0] + service.factor;
    return [adjusted + {count}, reply[1]];
}}
function h_publish_{i}(service: H_Active_{i}): void {{
    const answer = h_collect_{i}(service);
    const h_result_{i}: string = answer[1];
}}
"""
    raise ValueError(f"unknown members profile: {profile!r}")


def generate_workload_bytes(profile: str) -> bytes:
    target_bytes = (1024 if profile == "members_heldout_large" else 256) * 1024
    chunks: list[bytes] = []
    total = 0
    while total < target_bytes:
        chunk = workload_chunk(profile, len(chunks)).encode("ascii")
        chunks.append(chunk)
        total += len(chunk)
    return b"".join(chunks)


def mutate_tail(profile: str, source: bytes) -> tuple[bytes, int, int]:
    """Return the mutated source and the expected TS2322 line and column."""
    lines = source.splitlines(keepends=True)
    index = len(lines) - (2 if lines[-1] == b"}\n" else 1)
    original = lines[index]
    declaration, equals, expression = original.partition(b" = ")
    if not equals or not declaration.lstrip().startswith(b"const "):
        raise ValueError("expected a final typed result declaration in members workload")

    column = original.index(b"const ") + len(b"const ") + 1
    if profile == "tuples":
        column = original.index(b", ") + len(b", ") + 1
        expression = expression.replace(b"[1], ", b"[2], ", 1)
    elif profile == "members_heldout_large":
        expression = expression.replace(b"[1]", b"[0]", 1)
    else:
        declaration = declaration.replace(b": string", b": boolean", 1)
    lines[index] = declaration + equals + expression
    if lines[index] == original:
        raise ValueError("members workload mutation did not change the result declaration")
    return b"".join(lines), index + 1, column
