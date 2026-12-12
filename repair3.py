"""Recompute every empty flow value ([] / {}) from the matching HEAD value in the same prototype."""
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")
key_line = re.compile(r"^(\s*)([A-Za-z0-9_./-]+):\s*(#.*)?$")
empty_flow = re.compile(r"^(\s*)([A-Za-z0-9_./-]+): (\[\]|\{\})\s*(#.*)?$")
block_start = re.compile(r"^- ")
id_re = re.compile(r"^\s*id:\s*([^\s#]+)")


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
            m = id_re.match(line)
            if m:
                ident = m.group(1)
                break
        out.append((start, end, ident))
    return out


def head_kind(head_lines, key, indent, ordinal):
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
    return hits[ordinal] if ordinal < len(hits) else "missing"


changed = subprocess.run(["git", "diff", "--name-only", "--", "Resources/Prototypes", "Content.CMU/Resources/Prototypes"],
                         cwd=ROOT, capture_output=True, text=True).stdout.splitlines()

files = fixed = 0
for rel in changed:
    if not rel.endswith((".yml", ".yaml")):
        continue
    path = os.path.join(ROOT, rel)
    head_path = os.path.join(HEAD, rel)
    if not os.path.isfile(path) or not os.path.isfile(head_path):
        continue
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    head_lines = open(head_path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    head_blocks = {ident: (s, e) for s, e, ident in blocks_of(head_lines) if ident}
    seen = {}
    touched = False
    for s, e, ident in blocks_of(lines):
        head_range = head_blocks.get(ident)
        for i in range(s, e):
            m = empty_flow.match(lines[i])
            if not m:
                continue
            key = m.group(2)
            marker = (ident, key, indent_of(lines[i]))
            ordinal = seen.get(marker, 0)
            seen[marker] = ordinal + 1
            if not head_range:
                continue
            kind = head_kind(head_lines[head_range[0]:head_range[1]], key, indent_of(lines[i]), ordinal)
            if kind == "missing":
                continue
            replacement = "[]" if kind == "list" else "{}" if kind == "map" else ""
            newline = f"{m.group(1)}{key}:" + (f" {replacement}" if replacement else "") + (f" {m.group(4)}" if m.group(4) else "")
            if newline != lines[i]:
                lines[i] = newline
                fixed += 1
                touched = True
    if touched:
        files += 1
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines).rstrip("\n") + "\n")

print("files:", files, "lines:", fixed)
