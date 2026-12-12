"""Remove deleted ids from parent lists; delete prototypes left with no parent."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APPLY = "--apply" in sys.argv
ids = set(
    line.strip()
    for line in open(os.path.join(ROOT, "removed_job_ids.txt"), encoding="utf-8")
    if line.strip()
)
for line in open(os.path.join(ROOT, "support_deleted_ids.txt"), encoding="utf-8"):
    if line.strip():
        ids.add(line.strip().split(":", 1)[1])

block = re.compile(r"^- ")
parent_list = re.compile(r"^(\s+)parent:\s*\[(.*)\]\s*(#.*)?$")
parent_one = re.compile(r"^(\s+)parent:\s*([^\s#]+)\s*(#.*)?$")

paths = []
for base in ("Resources/Prototypes", "Content.CMU/Resources/Prototypes"):
    for dirpath, dirnames, names in os.walk(os.path.join(ROOT, base)):
        for name in names:
            if name.endswith((".yml", ".yaml")):
                paths.append(os.path.join(dirpath, name))

defined = set()
for path in paths:
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    starts = [i for i, line in enumerate(lines) if block.match(line)]
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(lines)
        match = re.match(r"^- type:\s*([^\s#]+)", lines[start])
        kind = match.group(1) if match else None
        for line in lines[start:end]:
            found = re.match(r"^\s+id:\s*([^\s#]+)", line)
            if found and kind:
                defined.add((kind, found.group(1)))
                break


def kind_of(lines, start, end):
    match = re.match(r"^- type:\s*([^\s#]+)", lines[start])
    return match.group(1) if match else None


files = fixed = dropped = 0
for path in paths:
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    drop = set()
    touched = False
    starts = [i for i, line in enumerate(lines) if block.match(line)]
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(lines)
        kind = kind_of(lines, start, end)
        for i in range(start, end):
            match = parent_list.match(lines[i])
            if match:
                items = [item.strip() for item in match.group(2).split(",") if item.strip()]
                kept = [item for item in items if (kind, item) in defined]
                if len(kept) == len(items):
                    continue
                touched = True
                if not kept:
                    drop.update(range(start, end))
                    dropped += 1
                else:
                    comment = f" {match.group(3)}" if match.group(3) else ""
                    lines[i] = f"{match.group(1)}parent: [{', '.join(kept)}]{comment}"
                    fixed += 1
                break
            match = parent_one.match(lines[i])
            if match and match.group(2) in ids and (kind, match.group(2)) not in defined:
                drop.update(range(start, end))
                dropped += 1
                touched = True
                break
    if not touched:
        continue
    kept_lines = [line for i, line in enumerate(lines) if i not in drop]
    body = [line for line in kept_lines if line.strip() and not line.lstrip().startswith("#")]
    files += 1
    if not APPLY:
        continue
    if not body:
        os.remove(path)
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(kept_lines).rstrip("\n") + "\n")

print("files:", files, "parent lists fixed:", fixed, "blocks dropped:", dropped, "(dry)" if not APPLY else "")
