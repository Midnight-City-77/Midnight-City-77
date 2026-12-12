"""Scan C# for string literals equal to a deleted job id. Fast version."""
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
ids = set(
    line.strip()
    for line in open(os.path.join(ROOT, "removed_job_ids.txt"), encoding="utf-8")
    if line.strip()
)
print("deleted ids:", len(ids))
literal = re.compile(r'"([A-Za-z0-9_]+)"')

BASES = [
    "Content.Server", "Content.Shared", "Content.Client", "Content.Tests",
    "Content.IntegrationTests", "Content.CMU", "Content.CMU.IntegrationTests",
    "Content.YAMLLinter", "Content.Packaging", "Content.MapRenderer",
    "Content.Replay", "Content.ModuleManager", "Content.Tools", "RobustToolbox",
]

hits = []
for base in BASES:
    path_base = os.path.join(ROOT, base)
    if not os.path.isdir(path_base):
        continue
    for dirpath, dirnames, files in os.walk(path_base):
        norm = dirpath.replace("\\", "/")
        if "/bin" in norm or "/obj" in norm or "/.git" in norm:
            continue
        for name in files:
            if not name.endswith(".cs"):
                continue
            path = os.path.join(dirpath, name)
            try:
                text = open(path, encoding="utf-8-sig", errors="ignore").read()
            except OSError:
                continue
            found = sorted(set(literal.findall(text)) & ids)
            if found:
                hits.append((os.path.relpath(path, ROOT).replace("\\", "/"), found))

print("files:", len(hits))
with open(os.path.join(ROOT, "cs_hits.txt"), "w", encoding="utf-8", newline="\n") as handle:
    for rel, found in hits:
        handle.write(f"{rel}: {', '.join(found)}\n")
for rel, found in hits:
    print(f"{rel}: {', '.join(found)}")
