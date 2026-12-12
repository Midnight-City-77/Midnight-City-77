"""For changed YAML files: give `[]` or `{}` to keys that HEAD filled and that are now empty."""
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
key_line = re.compile(r"^(\s*)([A-Za-z0-9_]+):\s*$")
item_line = re.compile(r"^(\s*)-\s")
map_line = re.compile(r"^(\s*)([A-Za-z0-9_]+):")

diff = subprocess.run(["git", "diff", "--name-only", "--", "Resources", "Content.CMU/Resources"],
                      cwd=ROOT, capture_output=True, text=True)
files = [line for line in diff.stdout.splitlines() if line.endswith((".yml", ".yaml"))]


def first_body(lines, index):
    nxt = index + 1
    while nxt < len(lines):
        body = lines[nxt]
        if not body.strip() or body.lstrip().startswith("#"):
            nxt += 1
            continue
        break
    return nxt if nxt < len(lines) else None


def filled_keys(lines):
    lists = set()
    maps = set()
    for index, line in enumerate(lines):
        match = key_line.match(line)
        if not match:
            continue
        indent = len(match.group(1))
        nxt = first_body(lines, index)
        if nxt is None:
            continue
        body = lines[nxt]
        item = item_line.match(body)
        if item and len(item.group(1)) >= indent:
            lists.add((indent, match.group(2)))
            continue
        deeper = map_line.match(body)
        if deeper and len(deeper.group(1)) > indent:
            maps.add((indent, match.group(2)))
    return lists, maps


fixed_lists = 0
fixed_maps = 0
touched = 0
for rel in files:
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        continue
    head = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, text=True)
    if head.returncode != 0:
        continue
    head_lists, head_maps = filled_keys(head.stdout.splitlines())
    if not head_lists and not head_maps:
        continue
    with open(path, encoding="utf-8-sig") as handle:
        lines = handle.read().splitlines()
    changed = False
    for index, line in enumerate(lines):
        match = key_line.match(line)
        if not match:
            continue
        indent = len(match.group(1))
        key = (indent, match.group(2))
        if key not in head_lists and key not in head_maps:
            continue
        nxt = first_body(lines, index)
        still_list = False
        still_map = False
        if nxt is not None:
            body = lines[nxt]
            item = item_line.match(body)
            if item and len(item.group(1)) >= indent:
                still_list = True
            deeper = map_line.match(body)
            if deeper and len(deeper.group(1)) > indent:
                still_map = True
        if still_list or still_map:
            continue
        if key in head_lists:
            lines[index] = f"{match.group(1)}{match.group(2)}: []"
            fixed_lists += 1
        else:
            lines[index] = f"{match.group(1)}{match.group(2)}: {{}}"
            fixed_maps += 1
        changed = True
    if changed:
        touched += 1
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines).rstrip("\n") + "\n")

print(f"filled {fixed_lists} lists and {fixed_maps} mappings in {touched} files")
