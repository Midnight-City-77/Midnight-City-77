"""Turn ProtoId<JobPrototype> declarations that point at deleted job ids into plain strings."""
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
ids = set(
    line.strip()
    for line in open(os.path.join(ROOT, "removed_job_ids.txt"), encoding="utf-8")
    if line.strip()
)
field = re.compile(r'ProtoId<JobPrototype>(\?)?\s+(\w+)\s*=\s*"([A-Za-z0-9_]+)"')

changed = []
for base in ("Content.Server", "Content.Shared", "Content.Client", "Content.CMU"):
    for dirpath, dirnames, files in os.walk(os.path.join(ROOT, base)):
        norm = dirpath.replace("\\", "/")
        if "/bin" in norm or "/obj" in norm:
            continue
        for name in files:
            if not name.endswith(".cs"):
                continue
            path = os.path.join(dirpath, name)
            text = open(path, encoding="utf-8-sig", errors="ignore").read()
            out = []
            touched = False
            for line in text.splitlines():
                m = field.search(line)
                if m and m.group(3) in ids:
                    line = line.replace(f"ProtoId<JobPrototype>{m.group(1) or ''}", "string", 1)
                    touched = True
                out.append(line)
            if touched:
                changed.append(os.path.relpath(path, ROOT).replace("\\", "/"))
                with open(path, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write("\n".join(out) + "\n")

print("files changed:", len(changed))
for rel in changed:
    print(rel)
