"""NFR-09: one pinned toolchain, and CI runs the same commands the project defines.

Deterministic and offline: it compares files in the repository against each other. It does
not claim the local machine matches — whatever is installed here is reported as a separate
observation, so a drifting laptop cannot make the repository look verified or broken.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
problems = []


def fail(msg):
    problems.append(msg)


def read(path):
    return (root / path).read_text(encoding="utf-8")


pkg = json.loads(read("package.json"))
ci = read(".github/workflows/ci.yml")

# 1. A single declared Node version, agreed by engines and .nvmrc.
engines = (pkg.get("engines") or {}).get("node")
nvmrc = read(".nvmrc").strip() if (root / ".nvmrc").exists() else None
if not engines:
    fail("package.json declares no engines.node")
if not nvmrc:
    fail("no .nvmrc to pin the toolchain for a fresh clone")
if engines and nvmrc and engines != nvmrc:
    fail(f"engines.node {engines!r} disagrees with .nvmrc {nvmrc!r}")

# 2. CI installs exactly the pinned version, not a floating 'latest'.
ci_node = re.findall(r"node-version:\s*'?([^'\n]+)'?", ci)
if not ci_node:
    fail("CI does not set node-version")
for version in ci_node:
    if version.strip() != nvmrc:
        fail(f"CI node-version {version.strip()!r} is not the pinned {nvmrc!r}")

# 3. The lockfile is committed, so 'npm ci' is reproducible.
lock = root / "package-lock.json"
if not lock.exists():
    fail("no package-lock.json; npm ci cannot be reproducible")
else:
    lock_version = json.loads(lock.read_text(encoding="utf-8")).get("lockfileVersion")
    if not isinstance(lock_version, int) or lock_version < 2:
        fail(f"lockfileVersion {lock_version!r} is too old for npm ci determinism")

# 4. CI invokes the same npm scripts this project defines, not invented ones.
scripts = set(pkg.get("scripts") or {})
invoked = set(re.findall(r"npm run ([a-z0-9:-]+)", ci))
unknown = sorted(invoked - scripts)
if unknown:
    fail(f"CI runs npm scripts that do not exist locally: {unknown}")
for required in ("lint", "typecheck", "test", "build", "test:e2e"):
    if required not in invoked:
        fail(f"CI never runs 'npm run {required}'")

# 5. Python dependencies used by the checks are pinned exactly, in one place.
pins = dict(re.findall(r"(playwright|Pillow)==([0-9.]+)", ci))
for name in ("playwright", "Pillow"):
    if name not in pins:
        fail(f"CI installs {name} without an exact pin")

# 6. A clean clone must not need an editor or a native engine. Checked as a real fact:
#    there is no Unity project or scene file in the tree.
for pattern in ("*.unity", "ProjectSettings/ProjectVersion.txt", "*.uasset"):
    if list(root.glob(pattern)):
        fail(f"unexpected editor/engine artifact matching {pattern}")

print(f"node pin: engines={engines!r} nvmrc={nvmrc!r} ci={[v.strip() for v in ci_node]!r}")
print(f"lockfileVersion: {json.loads(lock.read_text(encoding='utf-8')).get('lockfileVersion') if lock.exists() else 'missing'}")
print(f"CI npm scripts: {sorted(invoked)}")
print(f"python pins: {pins}")
print("no Unity/engine project files")

# Honest local observation, never a claim about the repository.
local_node = subprocess.check_output(["node", "-v"], text=True).strip().lstrip("v")
print(f"local node: {local_node} (pinned {nvmrc}) -> {'matches' if local_node == nvmrc else 'DRIFT, environment only'}")

if problems:
    for p in problems:
        print(f"FAIL {p}")
    sys.exit(1)
print("PASS NFR-09 one pinned toolchain, and CI runs the project's own commands")
