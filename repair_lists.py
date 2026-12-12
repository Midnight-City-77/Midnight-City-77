"""Undo `key: []` where list items still follow it at the same or deeper indent."""
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
DIRS = [os.path.join(ROOT, "Resources"), os.path.join(ROOT, "Content.CMU", "Resources")]
empty_key = re.compile(r"^(\s*)(jobs|roles|allowedJobs): \[\]$")
list_item = re.compile(r"^\s*-\s")

fixed = 0
files = 0
for base in DIRS:
    for dirpath, _dirnames, filenames in os.walk(base):
        for name in filenames:
            if not name.endswith((".yml", ".yaml")):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8-sig") as handle:
                lines = handle.read().splitlines()
            changed = False
            for index, line in enumerate(lines):
                match = empty_key.match(line)
                if not match:
                    continue
                indent = len(match.group(1))
                nxt = index + 1
                while nxt < len(lines):
                    body = lines[nxt]
                    if not body.strip() or body.lstrip().startswith("#"):
                        nxt += 1
                        continue
                    break
                if nxt < len(lines) and list_item.match(lines[nxt]) and (len(lines[nxt]) - len(lines[nxt].lstrip())) >= indent:
                    lines[index] = f"{match.group(1)}{match.group(2)}:"
                    fixed += 1
                    changed = True
            if changed:
                files += 1
                with open(path, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write("\n".join(lines).rstrip("\n") + "\n")

print(f"repaired {fixed} keys in {files} files")
