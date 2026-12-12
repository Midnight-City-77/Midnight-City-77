"""List C# files that name a job id deleted from the working tree (vs HEAD).

Usage: py -3 cs_job_refs.py
"""
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
block_start = re.compile(r"^- ")
type_line = re.compile(r"^- type:\s*(\S+)\s*$")
key_line = re.compile(r"^  (id|parent):\s*(\S+)\s*$")


def job_ids(lines):
    ids = set()
    starts = [i for i, line in enumerate(lines) if block_start.match(line)]
    for index, start in enumerate(starts):
        m = type_line.match(lines[start])
        if not m or m.group(1) != "job":
            continue
        end = starts[index + 1] if index + 1 < len(starts) else len(lines)
        for line in lines[start:end]:
            k = key_line.match(line)
            if k and k.group(1) == "id":
                ids.add(k.group(2))
                break
    return ids


def read(path):
    with open(path, encoding="utf-8-sig") as handle:
        return handle.read().splitlines()


changed = subprocess.run(["git", "diff", "--name-only", "--", "Resources", "Content.CMU/Resources"],
                         cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
removed = set()
for rel in changed:
    if not rel.endswith((".yml", ".yaml")):
        continue
    head = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, text=True)
    if head.returncode != 0:
        continue
    before = job_ids(head.stdout.lstrip("\ufeff").splitlines())
    path = os.path.join(ROOT, rel)
    after = job_ids(read(path)) if os.path.isfile(path) else set()
    removed |= before - after
removed.discard("CMJobBase")
print("removed job ids:", len(removed))

hits = []
for base in ("Content.Server", "Content.Shared", "Content.Client", "Content.Tests", "Content.IntegrationTests", "Content.CMU/Server", "Content.CMU/Shared", "Content.CMU/Client", "Content.CMU.IntegrationTests"):
    base_path = os.path.join(ROOT, base)
    if not os.path.isdir(base_path):
        continue
    for dirpath, _d, files in os.walk(base_path):
        for name in files:
            if not name.endswith(".cs"):
                continue
            path = os.path.join(dirpath, name)
            try:
                text = open(path, encoding="utf-8-sig").read()
            except OSError:
                continue
            found = sorted({i for i in removed if re.search(r'"' + re.escape(i) + r'"', text)})
            if found:
                hits.append((os.path.relpath(path, ROOT).replace("\\", "/"), found))

print("files with hardcoded deleted job ids:", len(hits))
for rel, ids in hits:
    print(f"{rel}: {', '.join(ids)}")
