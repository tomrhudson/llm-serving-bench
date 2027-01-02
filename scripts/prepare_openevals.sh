#!/bin/bash
# Run from a fresh private workspace inside a disposable Ubuntu VM.
# Supply the authorized DeepSWE export at ds/tasks (no credentials or solutions).
set -euo pipefail
umask 077
test -d ds/tasks
test ! -e auto
test ! -e upstream
test ! -e tb
test ! -e runtimes
runner=$(realpath "$(dirname "$0")/run_openevals.py")
pin() {
    python3 -c 'import runpy,sys; print(runpy.run_path(sys.argv[1])["PINS"][sys.argv[2]])' "$runner" "$1"
}
fetch() {
    curl -fsSL "https://codeload.github.com/$1/tar.gz/$(pin "$2")" -o "$3.tgz"
    echo "$4  $3.tgz" | sha256sum -c -
    mkdir "$3"
    tar xzf "$3.tgz" --strip-components=1 -C "$3"
}
fetch NielsRogge/harbor-hf-jobs openevals upstream d0faf5028e688b3b2c88caa34ffcf8ff70464efc0bc7afd49fa3aa8310fc8ba0
fetch zapier/AutomationBench automation auto d2965b8bf3e99a09faf31fe2260ffefdbc2143918b9a1377ebfc43a8b63bc8fa
fetch harbor-framework/terminal-bench-2-1 terminal tb aa992a8848a1f3ed5191a34fa72ed5700d67dd9f968413a0e0a567b6188cb527

python3 -m venv venv
venv/bin/pip install uv==0.14.0
(cd auto && ../venv/bin/uv sync --python 3.13 --no-dev --frozen)
auto/.venv/bin/python - "$runner" <<'PY'
import hashlib, json, runpy, sys
from pathlib import Path
from automationbench.domains import get_combined_dataset
runner = runpy.run_path(sys.argv[1])
subset = {}
for domain in runner["DOMAINS"]:
    info = [r["info"] for r in get_combined_dataset([domain])]
    names = [(json.loads(r) if isinstance(r, str) else r)["task_name"] for r in info]
    subset[domain] = sorted(names, key=lambda n: hashlib.sha256(n.encode()).hexdigest())[:50]
if runner["digest"](subset)[:12] != runner["PINS"]["subset"]:
    raise SystemExit("Sample mismatch")
Path("subset.json").write_text(json.dumps(subset))
PY

mkdir -p runtimes/{arm64,x64} wheels grader pybase
(
    cd runtimes
    curl -fsSL https://nodejs.org/dist/v22.21.1/SHASUMS256.txt -o sums
    for arch in arm64 x64; do
        file=node-v22.21.1-linux-$arch.tar.gz
        curl -fsSL "https://nodejs.org/dist/v22.21.1/$file" -o "$file"
        grep "  $file$" sums | sha256sum -c -
        tar xzf "$file" -C "$arch" --strip-components=1
    done
)
nodearch=arm64
if [ "$(uname -m)" = x86_64 ]; then nodearch=x64; fi
export PATH="$PWD/runtimes/$nodearch/bin:$PATH"
npm install --prefix runtimes/pi --ignore-scripts --no-fund --no-audit "@earendil-works/pi-coding-agent@$(pin pi)"
PI_OFFLINE=1 runtimes/pi/node_modules/.bin/pi --version
UV_PYTHON_INSTALL_DIR="$PWD/pybase" venv/bin/uv python install cpython-3.13-linux-x86_64-gnu
cp -rL "$(find pybase -maxdepth 1 -type d -name 'cpython-*' | head -1)" grader/python313
install_grader() {
    venv/bin/uv pip install --target "$1" --python-platform x86_64-manylinux_2_28 --python-version 3.13 "${@:2}"
}
install_grader grader/lib pytest==8.4.1 pytest-json-ctrf==0.3.5 chess==1.11.2 requests==2.32.4 rdflib==7.1.4
for name in $(python3 -c 'import runpy,sys;print(*runpy.run_path(sys.argv[1])["EXTRAS"])' "$runner"); do
    mapfile -t deps < <(awk '$1=="-w" && $2!~/^pytest/ {print $2}' "tb/tasks/$name/tests/test.sh")
    install_grader "grader/$name" "${deps[@]}"
done
venv/bin/pip download --only-binary=:all: --python-version 311 --implementation cp --abi abi3 \
    --platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64 -d wheels polars==1.39.3
