"""Turn `key:` lines that lost all their list items into `key: []`."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DIRS = [os.path.join(ROOT, "Resources"), os.path.join(ROOT, "Content.CMU", "Resources")]
key_line = re.compile(r"^(\s*)(jobs|roles|allowedJobs):\s*$")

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
                match = key_line.match(line)
                if not match:
                    continue
                indent = len(match.group(1))
                nxt = index + 1
                has_child = False
                while nxt < len(lines):
                    body = lines[nxt]
                    if not body.strip() or body.lstrip().startswith("#"):
                        nxt += 1
                        continue
                    if len(body) - len(body.lstrip()) <= indent:
                        break
                    has_child = True
                    break
                if has_child:
                    continue
                lines[index] = f"{match.group(1)}{match.group(2)}: []"
                fixed += 1
                changed = True
            if changed:
                files += 1
                with open(path, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write("\n".join(lines).rstrip("\n") + "\n")

print(f"fixed {fixed} empty list keys in {files} files")
