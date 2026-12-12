"""Turn keys emptied by the sweep into empty lists/maps, using HEAD as the reference."""
import os
import re
import subprocess

import yaml


class Loader(yaml.SafeLoader):
    pass


Loader.add_multi_constructor("!", lambda loader, suffix, node: loader.construct_mapping(node) if isinstance(node, yaml.MappingNode) else None)

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")
null_key = re.compile(r"^(\s*)([A-Za-z0-9_./-]+):\s*(#.*)?$")


def collect(node, lists, maps):
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(value, list) and value:
                lists.add(str(key))
            elif isinstance(value, dict) and value:
                maps.add(str(key))
            collect(value, lists, maps)
    elif isinstance(node, list):
        for value in node:
            collect(value, lists, maps)


changed = subprocess.run(["git", "diff", "--name-only", "--", "Resources/Prototypes", "Content.CMU/Resources/Prototypes"],
                         cwd=ROOT, capture_output=True, text=True).stdout.splitlines()

files = 0
lines_fixed = 0
for rel in changed:
    if not rel.endswith((".yml", ".yaml")):
        continue
    head_path = os.path.join(HEAD, rel)
    if not os.path.isfile(head_path):
        continue
    lists, maps = set(), set()
    try:
        for doc in yaml.load_all(open(head_path, encoding="utf-8-sig", errors="ignore"), Loader=Loader):
            collect(doc, lists, maps)
    except yaml.YAMLError:
        continue
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        continue
    out = []
    touched = False
    for line in open(path, encoding="utf-8-sig", errors="ignore").read().splitlines():
        match = null_key.match(line)
        if match and match.group(2) in lists:
            out.append(f"{match.group(1)}{match.group(2)}: []" + (f" {match.group(3)}" if match.group(3) else ""))
            touched = True
            lines_fixed += 1
        elif match and match.group(2) in maps:
            out.append(f"{match.group(1)}{match.group(2)}: {{}}" + (f" {match.group(3)}" if match.group(3) else ""))
            touched = True
            lines_fixed += 1
        else:
            out.append(line)
    if touched:
        files += 1
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(out).rstrip("\n") + "\n")

print("files repaired:", files, "keys repaired:", lines_fixed)
