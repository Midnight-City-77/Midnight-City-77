"""Match current YAML node trees to HEAD and fix keys emptied by the sweep, by exact path."""
import os
import re
import subprocess

import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")
key_text = re.compile(r"^(\s*)([A-Za-z0-9_./-]+):(\s*)(#.*)?$")


def compose(path):
    try:
        with open(path, encoding="utf-8-sig", errors="ignore") as handle:
            return [yaml.compose_all(handle, Loader=yaml.SafeLoader) for _ in [0]][0]
    except Exception:
        return None


def compose_all(path):
    try:
        with open(path, encoding="utf-8-sig", errors="ignore") as handle:
            return [doc for doc in yaml.compose_all(handle, Loader=yaml.SafeLoader)]
    except Exception:
        return None


def mapping_items(node):
    if not isinstance(node, yaml.MappingNode):
        return {}
    return {key.value: value for key, value in node.value}


changed = subprocess.run(["git", "diff", "--name-only", "--", "Resources/Prototypes", "Content.CMU/Resources/Prototypes"],
                         cwd=ROOT, capture_output=True, text=True).stdout.splitlines()

files = edits = 0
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

    wanted = {}  # line index -> replacement text

    def walk(cur, head):
        if isinstance(cur, yaml.MappingNode):
            head_items = mapping_items(head)
            for key_node, value_node in cur.value:
                name = key_node.value
                other = head_items.get(name)
                if isinstance(value_node, yaml.ScalarNode) and value_node.value in ("", "~", "null") and not value_node.style:
                    if isinstance(other, yaml.SequenceNode):
                        wanted[value_node.start_mark.line] = "[]"
                    elif isinstance(other, yaml.MappingNode):
                        wanted[value_node.start_mark.line] = "{}"
                elif isinstance(value_node, yaml.ScalarNode) and value_node.value in ("[]", "{}"):
                    if isinstance(other, yaml.ScalarNode) and other.value in ("", "~", "null"):
                        wanted[value_node.start_mark.line] = ""
                    elif isinstance(other, yaml.SequenceNode) and value_node.value != "[]":
                        wanted[value_node.start_mark.line] = "[]"
                    elif isinstance(other, yaml.MappingNode) and value_node.value != "{}":
                        wanted[value_node.start_mark.line] = "{}"
                else:
                    walk(value_node, other)
        elif isinstance(cur, yaml.SequenceNode) and isinstance(head, yaml.SequenceNode):
            for index, item in enumerate(cur.value):
                if index < len(head.value):
                    walk(item, head.value[index])

    for index, doc in enumerate(current_docs):
        if index < len(head_docs):
            walk(doc, head_docs[index])

    if not wanted:
        continue
    lines = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    touched = False
    for line_index, replacement in wanted.items():
        if line_index >= len(lines):
            continue
        line = lines[line_index]
        if not key_text.match(line):
            # the value node may start on the key line; rewrite the tail
            match = re.match(r"^(\s*[^:#]+:)(.*)$", line)
            if not match:
                continue
            tail = match.group(2).split("#")[0].strip()
            if tail not in ("[]", "{}", ""):
                continue
            comment = " #" + line.split("#", 1)[1] if "#" in line else ""
            lines[line_index] = f"{match.group(1)}" + (f" {replacement}" if replacement else "") + comment
            touched = True
            edits += 1
            continue
        m = key_text.match(line)
        lines[line_index] = f"{m.group(1)}{m.group(2)}:" + (f" {replacement}" if replacement else "") + (f" {m.group(4)}" if m.group(4) else "")
        touched = True
        edits += 1
    if touched:
        files += 1
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines).rstrip("\n") + "\n")

print("files:", files, "lines:", edits)
