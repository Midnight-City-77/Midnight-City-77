"""Delete every job prototype that is not under _MC77, plus children and references.

Usage: py -3 delete_all_jobs.py [--apply]
"""
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
APPLY = "--apply" in sys.argv

block_start = re.compile(r"^- ")
type_line = re.compile(r"^- type:\s*([^\s#]+)\s*(#.*)?$")
key_line = re.compile(r"^  (id|parent):\s*([^\s#]+)")
list_scalar = re.compile(r"^(\s*)-\s+([^\s#]+)\s*(#.*)?$")
list_entry = re.compile(r"^(\s*)-\s+(id|proto):\s*([^\s#]+)")
map_key = re.compile(r"^(\s*)([A-Za-z0-9_]+):\s*(.*?)\s*$")
field_ref = re.compile(r"^(\s*)(job|job_id|jobId|settings|baseCaste|role|headOfDepartment|department|jobs|roles|allowedJobs|JobProto|whitelistParent):\s*(\S+)\s*(#.*)?$")
inline_list = re.compile(r"^(\s*)(jobs|roles):\s*\[(.*)\]\s*$")

KEEP = {"CMJobBase"}
KEEP_PATHS = ("_MC77",)


def is_kept_path(path):
    norm = path.replace("\\", "/")
    return any(part in norm for part in KEEP_PATHS)


def yaml_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        norm = dirpath.replace("\\", "/")
        if "/.git" in norm or "/bin/" in norm or "/obj/" in norm or "Resources/Prototypes" not in norm:
            continue
        for name in filenames:
            if name.endswith((".yml", ".yaml")):
                yield os.path.join(dirpath, name)


def read(path):
    with open(path, encoding="utf-8-sig") as handle:
        return handle.read().splitlines()


def parse(lines):
    starts = [i for i, line in enumerate(lines) if block_start.match(line)]
    out = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(lines)
        match = type_line.match(lines[start])
        kind = match.group(1) if match else None
        ident = parent = None
        for line in lines[start:end]:
            match = key_line.match(line)
            if not match:
                continue
            if match.group(1) == "id" and ident is None:
                ident = match.group(2)
            elif match.group(1) == "parent" and parent is None:
                parent = match.group(2)
        out.append((start, end, kind, ident, parent))
    return out


files = [(path, read(path)) for path in yaml_files()]
print("yaml files scanned:", len(files))

removed = set()
for path, lines in files:
    if is_kept_path(path):
        continue
    for _s, _e, kind, ident, _p in parse(lines):
        if kind == "job" and ident:
            removed.add(ident)
removed -= KEEP
print("job ids to delete:", len(removed))

for _round in range(20):
    found = [
        entry[3]
        for path, lines in files
        if not is_kept_path(path)
        for entry in parse(lines)
        if entry[4] in removed and entry[3] and entry[2] == "job"
    ]
    fresh = set(found) - removed
    if not fresh:
        break
    removed |= fresh
    print(f"children round: +{len(fresh)}")

print("ids to delete (jobs + children):", len(removed))
with open(os.path.join(ROOT, "removed_job_ids.txt"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(sorted(removed)) + "\n")


def drop_blocks(lines):
    drop = set()
    for start, end, kind, ident, parent in parse(lines):
        if kind == "job" and ident and ident in removed:
            drop.update(range(start, end))
        elif kind == "job" and parent and parent in removed:
            drop.update(range(start, end))
    return drop


def drop_refs(lines):
    drop = set()
    stats = Counter()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            index += 1
            continue
        match = list_entry.match(line)
        if match and match.group(3) in removed:
            indent = len(match.group(1))
            drop.add(index)
            nxt = index + 1
            while nxt < len(lines):
                body = lines[nxt]
                if body.strip() and not body.lstrip().startswith("#") and len(body) - len(body.lstrip()) <= indent:
                    break
                drop.add(nxt)
                nxt += 1
            stats["list entry"] += 1
            index = nxt
            continue
        match = list_scalar.match(line)
        if match and match.group(2) in removed:
            drop.add(index)
            stats["list scalar"] += 1
            index += 1
            continue
        match = inline_list.match(line)
        if match:
            items = [item.strip() for item in match.group(3).split(",") if item.strip()]
            kept = [item for item in items if item not in removed]
            if len(kept) != len(items):
                stats["inline list"] += 1
                if not kept:
                    drop.add(index)
                else:
                    lines[index] = f"{match.group(1)}{match.group(2)}: [{', '.join(kept)}]"
                index += 1
                continue
        match = field_ref.match(line)
        if match and match.group(3) in removed:
            drop.add(index)
            stats["field " + match.group(2)] += 1
            index += 1
            continue
        match = map_key.match(line)
        if match and match.group(2) in removed:
            value = match.group(3).split("#")[0].strip()
            if value == "" or value.startswith("[") or re.fullmatch(r"-?\d+", value):
                indent = len(match.group(1))
                drop.add(index)
                nxt = index + 1
                while nxt < len(lines):
                    body = lines[nxt]
                    if not body.strip() or body.lstrip().startswith("#"):
                        drop.add(nxt)
                        nxt += 1
                        continue
                    body_indent = len(body) - len(body.lstrip())
                    if body_indent < indent or (body_indent == indent and not body.lstrip().startswith("-")):
                        break
                    drop.add(nxt)
                    nxt += 1
                stats["mapping key"] += 1
                index = nxt
                continue
        index += 1
    return drop, stats


stats = Counter()
written = 0
emptied = []
for path, lines in files:
    if is_kept_path(path):
        continue
    drop = drop_blocks(lines)
    ref_drop, ref_stats = drop_refs(lines)
    drop |= ref_drop
    stats.update(ref_stats)
    if not drop:
        continue
    kept = [line for i, line in enumerate(lines) if i not in drop]
    body = [line for line in kept if line.strip() and not line.lstrip().startswith("#")]
    written += 1
    if not body:
        emptied.append(path)
        continue
    if APPLY:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(kept).rstrip("\n") + "\n")

if APPLY:
    for path in emptied:
        os.remove(path)

print("reference drops:", stats.most_common())
print("files changed:", written, "files deleted (emptied):", len(emptied))
if not APPLY:
    print("DRY RUN. Nothing written.")
