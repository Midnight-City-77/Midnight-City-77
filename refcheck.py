"""Report leftover references to deleted job ids in YAML and static C# ProtoId fields."""
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
ids = set(
    line.strip()
    for line in open(os.path.join(ROOT, "removed_job_ids.txt"), encoding="utf-8")
    if line.strip()
)
word = re.compile(r"[A-Za-z0-9_]+")
cs_field = re.compile(r'(ProtoId<(?:JobPrototype|JobPrototype\?)>)\s+\w+\s*=\s*"([A-Za-z0-9_]+)"')

yaml_hits = []
for base in ("Resources", "Content.CMU/Resources"):
    for dirpath, dirnames, files in os.walk(os.path.join(ROOT, base)):
        norm = dirpath.replace("\\", "/")
        if "/_MC77" in norm:
            continue
        for name in files:
            if not name.endswith((".yml", ".yaml")):
                continue
            path = os.path.join(dirpath, name)
            try:
                lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
            except OSError:
                continue
            found = [(i + 1, line) for i, line in enumerate(lines) if ids & set(word.findall(line))]
            if found:
                yaml_hits.append((os.path.relpath(path, ROOT).replace("\\", "/"), found))

print("YAML files with leftover deleted-id text:", len(yaml_hits))
with open(os.path.join(ROOT, "yaml_leftovers.txt"), "w", encoding="utf-8", newline="\n") as out:
    for rel, found in yaml_hits:
        for lineno, line in found:
            out.write(f"{rel}:{lineno}: {line.strip()}\n")
for rel, found in yaml_hits[:40]:
    print(rel, len(found), "->", found[0][1].strip()[:100])

cs_hits = []
for base in ("Content.Server", "Content.Shared", "Content.Client", "Content.CMU"):
    base_path = os.path.join(ROOT, base)
    if not os.path.isdir(base_path):
        continue
    for dirpath, dirnames, files in os.walk(base_path):
        norm = dirpath.replace("\\", "/")
        if "/bin" in norm or "/obj" in norm:
            continue
        for name in files:
            if not name.endswith(".cs"):
                continue
            path = os.path.join(dirpath, name)
            try:
                text = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
            except OSError:
                continue
            for i, line in enumerate(text):
                match = cs_field.search(line)
                if match and match.group(2) in ids:
                    cs_hits.append(f"{os.path.relpath(path, ROOT).replace(chr(92), '/')}:{i + 1}: {line.strip()}")

print("C# static ProtoId<JobPrototype> fields naming deleted ids:", len(cs_hits))
for line in cs_hits:
    print(line)
