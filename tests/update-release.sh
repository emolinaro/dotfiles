#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
fixtures="$ROOT/tests/fixtures/update-release"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/bin" "$scratch/home"

# Fixture commits shared by the stubs and the assertions. The stub curl serves
# them through these exported variables, so nothing here touches the network.
HAPPY_TAG_OBJECT=1111111111111111111111111111111111111111
HAPPY_COMMIT_V2=2222222222222222222222222222222222222222
HAPPY_COMMIT_V3=3333333333333333333333333333333333333333
SIDE_COMMIT_V1=8888888888888888888888888888888888888888
SIDE_COMMIT_V9=9999999999999999999999999999999999999999
STALE_REV=4444444444444444444444444444444444444444
export HAPPY_TAG_OBJECT HAPPY_COMMIT_V2 HAPPY_COMMIT_V3 SIDE_COMMIT_V1 SIDE_COMMIT_V9

# Run with UPDATE_RELEASE_RECORD=1 to rewrite the golden fixtures from the
# stubbed world instead of comparing against them; review before committing.
record="${UPDATE_RELEASE_RECORD:-0}"

pass_count=0
fail_count=0

pass() {
  pass_count=$((pass_count + 1))
  echo "ok - $1"
}

fail() {
  fail_count=$((fail_count + 1))
  echo "not ok - $1" >&2
}

assert_status() {
  if [[ "$3" == "$2" ]]; then
    pass "$1"
  else
    fail "$1 (expected exit $2, got $3)"
  fi
}

assert_contains() {
  if grep -qF -- "$2" "$3"; then
    pass "$1"
  else
    fail "$1 (missing: $2)"
  fi
}

assert_equals() {
  if [[ "$3" == "$2" ]]; then
    pass "$1"
  else
    fail "$1"
    printf 'expected: %s\nactual:   %s\n' "$2" "$3" >&2
  fi
}

assert_file_equals() {
  if cmp -s "$2" "$3"; then
    pass "$1"
  else
    fail "$1"
    diff -u "$2" "$3" >&2 || true
  fi
}

assert_absent() {
  if [[ ! -e "$2" ]]; then
    pass "$1"
  else
    fail "$1 ($2 exists)"
  fi
}

check_golden() {
  local golden="$fixtures/$1"
  if [[ "$record" == "1" ]]; then
    cp "$2" "$golden"
    echo "recorded $1"
    return 0
  fi
  if diff -u "$golden" "$2" >/dev/null; then
    pass "$1 matches the golden fixture"
  else
    fail "$1 does not match the golden fixture"
    diff -u "$golden" "$2" >&2 || true
  fi
}

assert_repo_unchanged() {
  assert_file_equals "$1: flake.nix unchanged" "$fixtures/flake.nix" "$repo/flake.nix"
  assert_file_equals "$1: flake.lock unchanged" "$fixtures/flake.lock" "$repo/flake.lock"
  assert_file_equals "$1: dummyrel.nix unchanged" "$fixtures/dummyrel.nix" "$repo/packages/dummyrel.nix"
}

# --- Stubbed commands ------------------------------------------------------------
#
# The stubs are written with the running bash as their interpreter so they
# also execute inside the sandboxed flake check. curl answers the fixture
# GitHub API (emulating -f and -w '\n%{http_code}' as the updater calls it);
# nix serves deterministic prefetch hashes and moves flake.lock the way
# `nix flake update <input> --flake <root>` would.

cat >"$scratch/bin/curl" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
url=""
format=""
fail_on_error=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    https://*) url="$1" ;;
    -w) format="$2"; shift ;;
    -f*) fail_on_error=1 ;;
  esac
  shift
done
path="${url#https://api.github.com}"
emit() {
  local status="$1" body="$2"
  printf '%s' "$body"
  if [[ -n "$format" ]]; then
    printf '\n%s' "$status"
  fi
  if [[ "$status" != "200" && "$fail_on_error" == "1" ]]; then
    exit 22
  fi
  exit 0
}
case "$path" in
  /repos/fixture-owner/fixture-repo/releases/latest)
    emit 200 '{"tag_name": "v2.0.0"}'
    ;;
  /repos/fixture-owner/happy-repo)
    emit 200 '{"default_branch": "main"}'
    ;;
  /repos/fixture-owner/happy-repo/releases/latest)
    emit 200 '{"tag_name": "v3.0.0"}'
    ;;
  /repos/fixture-owner/happy-repo/git/ref/tags/v2.0.0)
    emit 200 '{"object": {"type": "tag", "sha": "'"$HAPPY_TAG_OBJECT"'"}}'
    ;;
  /repos/fixture-owner/happy-repo/git/tags/"$HAPPY_TAG_OBJECT")
    emit 200 '{"object": {"type": "commit", "sha": "'"$HAPPY_COMMIT_V2"'"}}'
    ;;
  /repos/fixture-owner/happy-repo/git/ref/tags/v3.0.0)
    emit 200 '{"object": {"type": "commit", "sha": "'"$HAPPY_COMMIT_V3"'"}}'
    ;;
  /repos/fixture-owner/happy-repo/compare/main..."$HAPPY_COMMIT_V2")
    emit 200 '{"status": "behind"}'
    ;;
  /repos/fixture-owner/happy-repo/compare/main..."$HAPPY_COMMIT_V3")
    emit 200 '{"status": "identical"}'
    ;;
  /repos/fixture-owner/side-repo)
    emit 200 '{"default_branch": "main"}'
    ;;
  /repos/fixture-owner/side-repo/releases/latest)
    emit 200 '{"tag_name": "v9.9.9"}'
    ;;
  /repos/fixture-owner/side-repo/git/ref/tags/v1.0.0)
    emit 200 '{"object": {"type": "commit", "sha": "'"$SIDE_COMMIT_V1"'"}}'
    ;;
  /repos/fixture-owner/side-repo/git/ref/tags/v9.9.9)
    emit 200 '{"object": {"type": "commit", "sha": "'"$SIDE_COMMIT_V9"'"}}'
    ;;
  /repos/fixture-owner/side-repo/compare/main..."$SIDE_COMMIT_V9")
    emit 200 '{"status": "diverged"}'
    ;;
  /repos/fixture-owner/happy-repo/git/ref/tags/*)
    emit 404 '{"message": "Not Found"}'
    ;;
  /repos/fixture-owner/side-repo/git/ref/tags/*)
    emit 404 '{"message": "Not Found"}'
    ;;
  /repos/fixture-owner/gone-repo*)
    echo "curl: (7) Failed to connect to api.github.com port 443: Connection refused" >&2
    exit 7
    ;;
esac
echo "stub curl: unexpected request: $url" >&2
exit 64
STUB

cat >"$scratch/bin/nix" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
if [[ "$1 $2" == "store prefetch-file" ]]; then
  url=""
  for arg in "$@"; do
    if [[ "$arg" == https://* ]]; then
      url="$arg"
    fi
  done
  printf '{"hash": "sha256-fake-%s"}\n' "${url##*/}"
  exit 0
fi
if [[ "$1 $2" == "flake update" ]]; then
  input="$3"
  flake_dir=""
  args=("$@")
  i=0
  for arg in "$@"; do
    if [[ "$arg" == "--flake" ]]; then
      flake_dir="${args[$((i + 1))]}"
    fi
    i=$((i + 1))
  done
  echo "flake update $input --flake $flake_dir" >>"$NIX_UPDATE_LOG"
  if [[ "$NIX_LOCK_REV" == "fail" ]]; then
    echo "stub nix: simulating a failed lock refresh" >&2
    exit 1
  fi
  tmp="$(mktemp)"
  jq --arg input "$input" --arg rev "$NIX_LOCK_REV" --arg ref "$NIX_LOCK_REF" \
    '.nodes[$input].locked.rev = $rev | .nodes[$input].original.ref = $ref' \
    "$flake_dir/flake.lock" >"$tmp"
  mv "$tmp" "$flake_dir/flake.lock"
  exit 0
fi
echo "stub nix: unexpected command: $*" >&2
exit 64
STUB
chmod +x "$scratch/bin/"*

repo=""
out=""
err=""
status=0
lock_ref="v3.0.0"
lock_rev="$HAPPY_COMMIT_V3"

make_repo() {
  repo="$scratch/$1"
  mkdir -p "$repo/scripts" "$repo/packages"
  # Resolve symlinks (macOS /var -> /private/var) so $repo matches the
  # physical ROOT the updater computes from its own location.
  repo="$(cd "$repo" && pwd -P)"
  cp "$ROOT/scripts/update-release.sh" "$repo/scripts/update-release.sh"
  cp "$fixtures/flake.nix" "$repo/flake.nix"
  cp "$fixtures/flake.lock" "$repo/flake.lock"
  cp "$fixtures/dummyrel.nix" "$repo/packages/dummyrel.nix"
  git -C "$repo" init -q -b main
  git -C "$repo" add .
}

run_updater() {
  out="$repo/run.stdout"
  err="$repo/run.stderr"
  status=0
  PATH="$scratch/bin:$PATH" HOME="$scratch/home" \
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null \
    NIX_UPDATE_LOG="$repo/nix-calls.log" \
    NIX_LOCK_REV="$lock_rev" NIX_LOCK_REF="$lock_ref" \
    bash "$repo/scripts/update-release.sh" "$@" >"$out" 2>"$err" || status=$?
}

# --- The packages/ path is byte-identical to the recorded golden ------------------

make_repo packages-happy
lock_ref="v2.0.0"
lock_rev="$HAPPY_COMMIT_V2"
run_updater dummyrel
assert_status "packages: updater succeeds" 0 "$status"
check_golden packages-happy.stdout "$out"
check_golden packages-happy.stderr "$err"

# --- Happy path: a flake input pinned to a release tag ------------------------------

make_repo flake-happy
lock_ref="v3.0.0"
lock_rev="$HAPPY_COMMIT_V3"
run_updater skills-input
assert_status "flake: updater succeeds" 0 "$status"
check_golden flake-happy.stdout "$out"
check_golden flake-happy.stderr "$err"
assert_contains "flake: url line rewritten" 'url = "github:fixture-owner/happy-repo/v3.0.0";' "$repo/flake.nix"
assert_contains "flake: lock moved with the pin" "\"rev\": \"$HAPPY_COMMIT_V3\"" "$repo/flake.lock"
assert_contains "flake: lock ref moved with the pin" '"ref": "v3.0.0"' "$repo/flake.lock"
assert_contains "flake: nix flake update invoked" "flake update skills-input --flake $repo" "$repo/nix-calls.log"

# --- Happy path: shorthand input declaration and an explicit version ----------------

make_repo flake-explicit
lock_ref="v3.0.0"
lock_rev="$HAPPY_COMMIT_V3"
run_updater shorthand-input 3.0.0
assert_status "flake: explicit version succeeds" 0 "$status"
assert_contains "flake: leading v is mirrored" 'url = "github:fixture-owner/happy-repo/v3.0.0";' "$repo/flake.nix"
assert_contains "flake: explicit version moved the lock" "\"rev\": \"$HAPPY_COMMIT_V3\"" "$repo/flake.lock"
assert_contains "flake: resolved commit printed" "Resolved commit for v3.0.0: $HAPPY_COMMIT_V3" "$out"

# --- Nothing to do when the pin and the lock already agree ----------------------------

make_repo flake-noop
lock_ref="v2.0.0"
lock_rev="$HAPPY_COMMIT_V2"
run_updater skills-input v2.0.0
assert_status "flake: no-op succeeds" 0 "$status"
assert_contains "flake: no-op message" "skills-input is already pinned at v2.0.0; nothing to do." "$out"
assert_absent "flake: no-op never calls nix" "$repo/nix-calls.log"
assert_repo_unchanged "flake: no-op"

# --- A stale lock is refreshed even when the pin already matches -------------------

make_repo flake-stale
tmp="$(mktemp)"
jq --arg rev "$STALE_REV" '.nodes["skills-input"].locked.rev = $rev' "$repo/flake.lock" >"$tmp"
mv "$tmp" "$repo/flake.lock"
lock_ref="v2.0.0"
lock_rev="$HAPPY_COMMIT_V2"
run_updater skills-input v2.0.0
assert_status "flake: stale lock refresh succeeds" 0 "$status"
assert_contains "flake: stale refresh announced" "skills-input is already pinned at v2.0.0; refreshing flake.lock" "$out"
assert_file_equals "flake: stale refresh leaves flake.nix untouched" "$fixtures/flake.nix" "$repo/flake.nix"
assert_contains "flake: stale lock caught up" "\"rev\": \"$HAPPY_COMMIT_V2\"" "$repo/flake.lock"
assert_contains "flake: stale refresh ran nix flake update" "flake update skills-input --flake $repo" "$repo/nix-calls.log"

# --- Refusals: verify everything, change nothing -------------------------------------

# --- A failed lock refresh leaves nothing behind -------------------------------------

make_repo flake-nix-failure
lock_ref="v3.0.0"
lock_rev="fail"
run_updater skills-input
assert_status "failed lock refresh refuses" 1 "$status"
assert_contains "failed lock refresh: reports the error" "Error: nix flake update failed for input skills-input" "$err"
assert_contains "failed lock refresh: nix was invoked" "flake update skills-input --flake $repo" "$repo/nix-calls.log"
assert_repo_unchanged "failed lock refresh"

make_repo flake-sidebranch
lock_ref="v9.9.9"
lock_rev="$SIDE_COMMIT_V9"
run_updater side-input
assert_status "sidebranch tag refuses" 1 "$status"
assert_contains "sidebranch: names the tag" "side-input tag v9.9.9" "$err"
assert_contains "sidebranch: names the default branch" "default branch main of fixture-owner/side-repo" "$err"
assert_repo_unchanged "sidebranch"
assert_absent "sidebranch: never calls nix" "$repo/nix-calls.log"

make_repo unknown-tool
run_updater mystery
assert_status "unknown tool refuses" 1 "$status"
assert_contains "unknown: package message" "Error: no such package file: $repo/packages/mystery.nix" "$err"
assert_contains "unknown: input message" "Error: no such flake input: mystery" "$err"
assert_contains "unknown: package listing" "Packages: dummyrel" "$err"
assert_equals "unknown: input listing" \
  "Flake inputs: nixpkgs branchy-input refless-input pathy-input side-input gone-input skills-input shorthand-input nix-darwin " \
  "$(grep '^Flake inputs:' "$err" || true)"
assert_repo_unchanged "unknown"
assert_absent "unknown: never calls nix" "$repo/nix-calls.log"

make_repo flake-branchy
run_updater branchy-input
assert_status "branch-pinned input refuses" 1 "$status"
assert_contains "branchy: refuses" \
  "flake input branchy-input is not pinned to a release tag: github:fixture-owner/happy-repo/main" "$err"
assert_repo_unchanged "branchy"
assert_absent "branchy: never calls nix" "$repo/nix-calls.log"

make_repo flake-refless
run_updater refless-input
assert_status "refless input refuses" 1 "$status"
assert_contains "refless: refuses" \
  "flake input refless-input is not pinned to a release tag: github:fixture-owner/happy-repo" "$err"
assert_repo_unchanged "refless"
assert_absent "refless: never calls nix" "$repo/nix-calls.log"

make_repo flake-pathy
run_updater pathy-input
assert_status "non-github input refuses" 1 "$status"
assert_contains "pathy: refuses" \
  "flake input pathy-input does not use a github url: path:./skills" "$err"
assert_repo_unchanged "pathy"
assert_absent "pathy: never calls nix" "$repo/nix-calls.log"

make_repo flake-missing-tag
run_updater skills-input v7.7.7
assert_status "missing tag refuses" 1 "$status"
assert_contains "missing tag: refuses" "Error: no such tag in fixture-owner/happy-repo: v7.7.7" "$err"
assert_repo_unchanged "missing tag"
assert_absent "missing tag: never calls nix" "$repo/nix-calls.log"

make_repo flake-unreachable
run_updater gone-input
assert_status "unreachable upstream refuses" 1 "$status"
assert_contains "unreachable: refuses" "Error: cannot reach the GitHub API for fixture-owner/gone-repo (tag lookup)" "$err"
assert_repo_unchanged "unreachable"
assert_absent "unreachable: never calls nix" "$repo/nix-calls.log"

if ((fail_count > 0)); then
  echo "$fail_count failing assertions in tests/update-release.sh" >&2
  exit 1
fi
echo "update-release tests passed ($pass_count assertions)"
