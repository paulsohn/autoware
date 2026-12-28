"""Check the callback migration against the frozen tree and its syntax inventory."""

import csv
import re
import subprocess
import sys
from pathlib import Path

base = "b763134de64b33019eb978c07eb82ec4496263a5"
files = subprocess.check_output(
    ["git", "diff", "--name-only", base, "--", "src"], text=True
).splitlines()
assert len(files) == 29
total = 0
for name in files:
    old = subprocess.check_output(["git", "show", base + ":" + name], text=True)
    new = Path(name).read_text()
    # Allow wrapping at the new line length, but no different token sequences.
    count = 0
    old_tokens = re.findall(r"\w+|[^\s\w]", old)
    new_tokens = re.findall(r"\w+|[^\s\w]", new)
    for a, b in zip(old_tokens, new_tokens, strict=True):
        if a != b:
            assert (a, b) == ("SharedPtr", "ConstSharedPtr"), name
            count += 1
    assert count > 0
    total += count
assert total == 78


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


before, after = map(read, sys.argv[1:])
assert len(before) == len(after) == 516
sites = 0
for a, b in zip(before, after, strict=True):
    assert a["file"] == b["file"] and a["api"] == b["api"]
    if a["category"] != b["category"]:
        assert (a["category"], b["category"]) == ("mutable_ptr", "const_ptr")
        assert (
            a["parameter"].replace("::SharedPtr", "::ConstSharedPtr") == b["parameter"]
        )
        sites += 1
assert sites == 49
print(f"{sites} registrations, {total} type substitutions in {len(files)} files")
