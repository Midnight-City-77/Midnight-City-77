"""Write removed_job_ids.txt: job ids defined in HEAD but not on disk."""
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
HEAD = os.path.join(os.environ.get("TEMP", "/tmp"), "headtree77")
type_line = re.compile(r"^- type:\s*([^\s#]+)")
key_line = re.compile(r"^\s+id:\s*([^\s#]+)")


def job_ids(base):
    ids = set()
    for dirpath, dirnames, names in os.walk(base):
        for name in names:
            if not name.endswith((".yml", ".yaml")):
                continue
            lines = open(os.path.join(dirpath, name), encoding="utf-8-sig", errors="ignore").read().splitlines()
            current_is_job = False
            for line in lines:
                if line.startswith("- "):
                    match = type_line.match(line)
                    current_is_job = bool(match and match.group(1) == "job")
                elif current_is_job:
                    match = key_line.match(line)
                    if match:
                        ids.add(match.group(1))
                        current_is_job = False
    return ids


head = job_ids(os.path.join(HEAD, "Resources", "Prototypes")) | job_ids(os.path.join(HEAD, "Content.CMU", "Resources", "Prototypes"))
now = job_ids(os.path.join(ROOT, "Resources", "Prototypes")) | job_ids(os.path.join(ROOT, "Content.CMU", "Resources", "Prototypes"))
removed = sorted(head - now - {"CMJobBase"})
with open(os.path.join(ROOT, "removed_job_ids.txt"), "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(removed) + "\n")
print("head:", len(head), "now:", len(now), "removed:", len(removed))
