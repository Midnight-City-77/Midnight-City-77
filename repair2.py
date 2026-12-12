"""Undo the bad null-key repair, then fix true null keys per prototype block against HEAD."""
import os
import re
import subprocess

import yaml


class Loader(yaml.SafeLoader):
    pass


Loader.add_multi_constructor("!", lambda loader, suffix, node: loader.construct_mapping(node) if isinstance(node, yaml.MappingNode) else None)

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")
key_line = re.compile(r"^(\s*)([A-Za-z0-9_./-]+):\s*(#.*)?$")
empty_flow = re.compile(r"^(\s*)([A-Za-z0-9_./-]+): (\[\]|\{\})\s*(#.*)?$")
block_start = re.compile(r"^- ")


def indent_of(line):
    return len(line) - len(line.lstrip())


def starts_item(line):
    stripped = line.lstrip()
    return stripped == "-" or stripped.startswith("- ")


def next_content(lines, start):
    for j in range(start + 1, len(lines)):
        if lines[j].strip() and not lines[j].lstrip().startswith("#"):
            return j
    return None


def blocks_of(lines):
    starts = [i for i, line in enumerate(lines) if block_start.match(line)]
    out = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(lines)
        ident = None
        for line in lines[start:end]:
            m = re.match(r"^\s*id:\s*([^\s#]+)", line)
            if m:
                ident = m.group(1)
                break
        out.append((start, end, ident))
    return out


def head_value_kind(head_lines, key, indent, ordinal):
    """Return 'list', 'map' or None for the ordinal-th occurrence of key at indent."""
    hits = []
    for i, line in enumerate(head_lines):
        m = key_line.match(line)
        if not m or m.group(2) != key or indent_of(line) != indent:
            continue
        j = next_content(head_lines, i)
        if j is None or indent_of(head_lines[j]) < indent:
            hits.append(None)
        elif starts_item(head_lines[j]):
            hits.append("list")
        else:
            hits.append("map")
    if ordinal < len(hits):
        return hits[ordinal]
    return None


changed = subprocess.run(["git", "diff", "--name-only", "--", "Resources/Prototypes", "Content.CMU/Resources/Prototypes"],
                         cwd=ROOT, capture_output=True, text=True).stdout.splitlines()

reverted = 0
fixed = 0
files = 0
for rel in changed:
    if not rel.endswith((".yml", ".yaml")):
        continue
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        continue
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    touched = False

    # 1. undo wrong rewrites: a flow value followed by a deeper block is invalid, restore the null key
    for i, line in enumerate(lines):
        m = empty_flow.match(line)
        if not m:
            continue
        j = next_content(lines, i)
        continues = j is not None and (
            indent_of(lines[j]) > indent_of(line)
            or (indent_of(lines[j]) == indent_of(line) and starts_item(lines[j]))
        )
        if continues:
            lines[i] = f"{m.group(1)}{m.group(2)}:" + (f" {m.group(4)}" if m.group(4) else "")
            reverted += 1
            touched = True

    # 2. fix true null keys using the matching HEAD prototype block
    head_path = os.path.join(HEAD, rel)
    if os.path.isfile(head_path):
        head_lines = open(head_path, encoding="utf-8-sig", errors="ignore").read().splitlines()
        head_blocks = {ident: (s, e) for s, e, ident in blocks_of(head_lines) if ident}
        seen = {}
        for s, e, ident in blocks_of(lines):
            head_range = head_blocks.get(ident)
            for i in range(s, e):
                m = key_line.match(lines[i])
                if not m:
                    continue
                j = next_content(lines, i)
                if j is not None and indent_of(lines[j]) > indent_of(lines[i]):
                    continue
                if j is not None and indent_of(lines[j]) == indent_of(lines[i]) and starts_item(lines[j]):
                    continue
                key = m.group(2)
                marker = (ident, key, indent_of(lines[i]))
                ordinal = seen.get(marker, 0)
                seen[marker] = ordinal + 1
                kind = head_value_kind(head_lines[head_range[0]:head_range[1]], key, indent_of(lines[i]), ordinal) if head_range else None
                if kind == "list":
                    replacement = "[]"
                elif kind == "map":
                    replacement = "{}"
                else:
                    continue
                lines[i] = f"{m.group(1)}{key}: {replacement}" + (f" {m.group(3)}" if m.group(3) else "")
                fixed += 1
                touched = True

    if touched:
        files += 1
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines).rstrip("\n") + "\n")

print("files:", files, "reverted:", reverted, "fixed:", fixed)
