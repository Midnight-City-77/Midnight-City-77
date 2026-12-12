"""Fix mapping values that became sequences because a job-keyed mapping entry was deleted."""
import os
import re
import subprocess

import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")


def compose_all(path):
    try:
        with open(path, encoding="utf-8-sig", errors="ignore") as handle:
            return list(yaml.compose_all(handle, Loader=yaml.SafeLoader))
    except Exception:
        return None


def mapping_items(node):
    if not isinstance(node, yaml.MappingNode):
        return {}
    return {key.value: value for key, value in node.value}


def indent_of(line):
    return len(line) - len(line.lstrip())


changed = subprocess.run(["git", "diff", "--name-only", "--", "Resources/Prototypes", "Content.CMU/Resources/Prototypes"],
                         cwd=ROOT, capture_output=True, text=True).stdout.splitlines()

files = fixed = removed = 0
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

    targets = []  # (key line, indent, value start)

    def walk(cur, head):
        if isinstance(cur, yaml.MappingNode):
            head_items = mapping_items(head)
            for key_node, value_node in cur.value:
                other = head_items.get(key_node.value)
                if isinstance(value_node, yaml.SequenceNode) and isinstance(other, yaml.MappingNode):
                    targets.append((key_node.start_mark.line, value_node.start_mark.line))
                else:
                    walk(value_node, other)
        elif isinstance(cur, yaml.SequenceNode) and isinstance(head, yaml.SequenceNode):
            for index, item in enumerate(cur.value):
                if index < len(head.value):
                    walk(item, head.value[index])

    for index, doc in enumerate(current_docs):
        if index < len(head_docs):
            walk(doc, head_docs[index])

    if not targets:
        continue
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    drop = set()
    for key_line, value_start in targets:
        key_indent = indent_of(lines[key_line])
        stop = value_start
        while stop < len(lines):
            line = lines[stop]
            if line.strip() and indent_of(line) <= key_indent:
                break
            drop.add(stop)
            stop += 1
        lines[key_line] = f"{' ' * key_indent}{lines[key_line].strip().split(':')[0]}: {{}}"
        fixed += 1
    removed += len(drop)
    kept = [line for i, line in enumerate(lines) if i not in drop]
    files += 1
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(kept).rstrip("\n") + "\n")

print("files:", files, "keys:", fixed, "lines removed:", removed)
