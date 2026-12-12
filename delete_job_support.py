"""Delete job support prototypes (spawn points, AI presets, loadouts, icons) of deleted jobs.

Matches prototypes to HEAD by kind and id, then deletes those whose HEAD version
referenced a deleted job id in a job-typed field.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")
APPLY = "--apply" in sys.argv
ids = set(
    line.strip()
    for line in open(os.path.join(ROOT, "removed_job_ids.txt"), encoding="utf-8")
    if line.strip()
)

block = re.compile(r"^- ")
type_re = re.compile(r"^- type:\s*([^\s#]+)")
id_re = re.compile(r"^\s+id:\s*([^\s#]+)")
job_field = re.compile(r"^\s+(job|jobs|allowedJobs|jobBlacklist|whitelistParent|baseCaste|role|roles|jobId|job_id|jobOverrides|startingGearJobOverrides):\s+([^\s#]+)")
job_item = re.compile(r"^\s+-\s+([^\s#]+)\s*(#.*)?$")
SUPPORT = {"entity", "randomHumanoidSettings", "roleLoadout", "jobIcon", "jobIconGroup"}


def blocks_of(path):
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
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
    return lines, out


def references_removed(body):
    refs = False
    in_list = False
    for line in body:
        match = job_field.match(line)
        if match:
            if match.group(2) in ids:
                return True
            in_list = True
            continue
        if in_list:
            item = job_item.match(line)
            if item:
                if item.group(1) in ids:
                    return True
                continue
            in_list = False
    return refs


doomed = set()
for base in ("Resources/Prototypes", "Content.CMU/Resources/Prototypes"):
    for dirpath, dirnames, names in os.walk(os.path.join(HEAD, base)):
        for name in names:
            if not name.endswith((".yml", ".yaml")):
                continue
            head_path = os.path.join(dirpath, name)
            rel = os.path.relpath(head_path, HEAD).replace("\\", "/")
            lines, entries = blocks_of(head_path)
            for start, end, kind, ident in entries:
                if kind not in SUPPORT or not ident:
                    continue
                body = lines[start:end]
                if kind == "entity":
                    is_spawn = any("- type: SpawnPoint" in line or "- type: SpawnPointJob" in line for line in body)
                    if not is_spawn and "SpawnPoint" not in ident:
                        continue
                if kind == "roleLoadout":
                    if not (ident.startswith("Job") and ident[3:] in ids):
                        continue
                if kind == "jobIcon" and ident not in ids:
                    continue
                if kind == "jobIconGroup" and ident not in ids:
                    continue
                if references_removed(body):
                    doomed.add((rel, kind, ident))

with open(os.path.join(ROOT, "support_deleted_ids.txt"), "w", encoding="utf-8", newline="\n") as handle:
    for rel, kind, ident in sorted(doomed):
        handle.write(f"{kind}:{ident}\n")
print("support prototypes to delete:", len(doomed))

deleted = 0
files = 0
for rel, kind, ident in doomed:
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        continue
    lines, entries = blocks_of(path)
    drop = set()
    for start, end, cur_kind, cur_id in entries:
        if cur_kind == kind and cur_id == ident:
            drop.update(range(start, end))
    if not drop:
        continue
    kept = [line for i, line in enumerate(lines) if i not in drop]
    body = [line for line in kept if line.strip() and not line.lstrip().startswith("#")]
    deleted += len(drop)
    files += 1
    if APPLY:
        if not body:
            os.remove(path)
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write("\n".join(kept).rstrip("\n") + "\n")

print("files changed:", files, "lines deleted:", deleted)
if not APPLY:
    print("DRY RUN")
