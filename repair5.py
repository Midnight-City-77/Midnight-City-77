"""Align current YAML to HEAD and repair keys emptied by the sweep.

- A flow value ([] / {}) where HEAD had nothing is restored to a null key.
- A null key where HEAD had a sequence or mapping is deleted.
"""
import os
import re
import subprocess

import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")
key_text = re.compile(r"^(\s*)([A-Za-z0-9_./-]+):(\s*)(#.*)?$")
DELETE = "__DELETE__"


def compose_all(path):
    try:
        with open(path, encoding="utf-8-sig", errors="ignore") as handle:
            return list(yaml.compose_all(handle, Loader=yaml.SafeLoader))
    except Exception:
        return None


def is_null(node):
    return isinstance(node, yaml.ScalarNode) and node.value in ("", "~", "null") and not node.style


def type_key(node):
    for key_node, value_node in node.value:
        if key_node.value == "type" and isinstance(value_node, yaml.ScalarNode):
            return value_node.value
    return None


def mapping_items(node):
    if not isinstance(node, yaml.MappingNode):
        return {}
    return {key.value: value for key, value in node.value}


changed = subprocess.run(["git", "diff", "--name-only", "--", "Resources/Prototypes", "Content.CMU/Resources/Prototypes"],
                         cwd=ROOT, capture_output=True, text=True).stdout.splitlines()

files = edits = deletes = 0
for rel in changed:
    if not rel.endswith((".yml", ".yaml")):
        continue
    path = os.path.join(ROOT, rel)
    head_path = os.path.join(HEAD, rel)
    if not os.path.isfile(path) or not os.path.isfile(head_path):
        continue
    current_docs = compose_all(path)
    head_docs = compose_all(head_path)
    if current_docs is None or head_docs is None:
        continue

    wanted = {}

    def walk(cur, head):
        if isinstance(cur, yaml.MappingNode):
            head_items = mapping_items(head)
            for key_node, value_node in cur.value:
                other = head_items.get(key_node.value)
                if is_null(value_node):
                    if isinstance(other, yaml.SequenceNode):
                        wanted[value_node.start_mark.line] = "[]"
                    elif isinstance(other, yaml.MappingNode):
                        wanted[value_node.start_mark.line] = "{}"
                elif isinstance(value_node, (yaml.MappingNode, yaml.SequenceNode)) and not value_node.value:
                    if other is None or is_null(other):
                        wanted[value_node.start_mark.line] = ""
                    elif isinstance(value_node, yaml.SequenceNode) and isinstance(other, yaml.MappingNode):
                        wanted[value_node.start_mark.line] = "{}"
                    elif isinstance(value_node, yaml.MappingNode) and isinstance(other, yaml.SequenceNode):
                        wanted[value_node.start_mark.line] = "[]"
                walk(value_node, other)
        elif isinstance(cur, yaml.SequenceNode) and isinstance(head, yaml.SequenceNode):
            by_type = {}
            for item in head.value:
                if isinstance(item, yaml.MappingNode):
                    key = type_key(item)
                    if key is not None:
                        by_type.setdefault(key, []).append(item)
            for index, item in enumerate(cur.value):
                match = None
                if isinstance(item, yaml.MappingNode):
                    candidates = by_type.get(type_key(item))
                    if candidates:
                        match = candidates.pop(0)
                if match is None and index < len(head.value):
                    match = head.value[index]
                walk(item, match)

    for index, doc in enumerate(current_docs):
        if index < len(head_docs):
            walk(doc, head_docs[index])

    if not wanted:
        continue
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    drop = {line_index for line_index, value in wanted.items() if value == DELETE}
    for line_index, value in wanted.items():
        if value == DELETE or line_index >= len(lines):
            continue
        line = lines[line_index]
        match = re.match(r"^(\s*)([A-Za-z0-9_./-]+):(.*)$", line)
        if not match:
            continue
        comment = " #" + line.split("#", 1)[1] if "#" in line else ""
        lines[line_index] = f"{match.group(1)}{match.group(2)}:" + (f" {value}" if value else "") + comment
        edits += 1
    deletes += len(drop)
    kept = [line for i, line in enumerate(lines) if i not in drop]
    files += 1
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(kept).rstrip("\n") + "\n")

print("files:", files, "restored:", edits, "deleted keys:", deletes)
