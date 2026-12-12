"""Final cleanup: drop entity blocks that still point at removed presets/jobs, restore empty maps."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")
APPLY = "--apply" in sys.argv
jobs = set(
    line.strip()
    for line in open(os.path.join(ROOT, "removed_job_ids.txt"), encoding="utf-8")
    if line.strip()
)
presets = set()
for line in open(os.path.join(ROOT, "support_deleted_ids.txt"), encoding="utf-8"):
    if line.strip():
        kind, ident = line.strip().split(":", 1)
        if kind == "randomHumanoidSettings":
            presets.add(ident)
ids = jobs | presets

block = re.compile(r"^- ")
type_re = re.compile(r"^- type:\s*([^\s#]+)")
id_re = re.compile(r"^\s+id:\s*([^\s#]+)")
ref_re = re.compile(r"^\s+(settings|randomHumanoidSettings|job|jobId|jobs|role):\s*([A-Za-z0-9_]+)\s*(#.*)?$")
key_re = re.compile(r"^(\s+)([A-Za-z0-9_]+):\s*(.*)$")
empty_ok = {"{ }", "{}", "[]", "[ ]", "null", "~"}

paths = []
for base in ("Resources/Prototypes", "Content.CMU/Resources/Prototypes"):
    for dirpath, dirnames, names in os.walk(os.path.join(ROOT, base)):
        for name in names:
            if name.endswith((".yml", ".yaml")):
                paths.append(os.path.join(dirpath, name))


def blocks(lines):
    starts = [i for i, line in enumerate(lines) if block.match(line)]
    out = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(lines)
        match = type_re.match(lines[start])
        kind = match.group(1) if match else None
        ident = None
        for line in lines[start:end]:
            found = id_re.match(line)
            if found:
                ident = found.group(1)
                break
        out.append((start, end, kind, ident))
    return out


deleted = fixed = 0
changed_files = 0
for path in paths:
    rel = os.path.relpath(path, ROOT).replace("\\", "/")
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    head_path = os.path.join(HEAD, rel)
    head_map = {}
    if os.path.isfile(head_path):
        head_lines = open(head_path, encoding="utf-8-sig", errors="ignore").read().splitlines()
        for start, end, kind, ident in blocks(head_lines):
            head_map[(kind, ident)] = head_lines[start:end]
    drop = set()
    touched = False
    for start, end, kind, ident in blocks(lines):
        if kind != "entity" or not ident:
            continue
        for i in range(start, end):
            found = ref_re.match(lines[i])
            if not found or found.group(2) not in ids:
                continue
            if found.group(1) in ("role", "jobs"):
                lines[i] = ""
                fixed += 1
                touched = True
                continue
            drop.update(range(start, end))
            deleted += 1
            touched = True
            break
    for start, end, kind, ident in blocks(lines):
        if any(i in drop for i in range(start, end)):
            continue
        head = head_map.get((kind, ident))
        if not head:
            continue
        head_values = {}
        for line in head:
            found = key_re.match(line)
            if found:
                head_values[(len(found.group(1)), found.group(2))] = found.group(3).strip()
        for i in range(start, end):
            found = key_re.match(lines[i])
            if not found or found.group(3).strip():
                continue
            old = head_values.get((len(found.group(1)), found.group(2)))
            if old in empty_ok and old:
                lines[i] = f"{found.group(1)}{found.group(2)}: {old if old in ('{ }', '{}', '[ ]', '[]') else old}"
                fixed += 1
                touched = True
    if not touched:
        continue
    kept = [line for i, line in enumerate(lines) if i not in drop]
    changed_files += 1
    if not APPLY:
        continue
    body = [line for line in kept if line.strip() and not line.lstrip().startswith("#")]
    if not body:
        os.remove(path)
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(kept).rstrip("\n") + "\n")

print("blocks deleted:", deleted, "empty values restored:", fixed, "files:", changed_files, "" if APPLY else "(dry)")
