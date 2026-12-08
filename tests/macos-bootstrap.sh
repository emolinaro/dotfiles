#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/bin"

# Exercise the real bootstrap with cold-store and sudo environment boundaries.
# No Nix daemon, privileges, network, or live home are used by this test.
cat >"$scratch/bin/nix" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
case "$*" in
  'store ping') ;;
  'flake archive '*)
    [[ "${NIX_CONFIG:-}" == 'access-tokens = github.com=fixture-token' ]]
    [[ "${BOOTSTRAP_PRIVILEGED:-0}" == 0 ]]
    echo authenticated-fetch >>"$BOOTSTRAP_TRACE"
    [[ "$BOOTSTRAP_FETCH_FAIL" == 0 ]] || exit 42
    touch "$BOOTSTRAP_STORE"
    ;;
  'build '*)
    [[ -e "$BOOTSTRAP_STORE" && "${BOOTSTRAP_PRIVILEGED:-0}" == 0 ]]
    echo user-build >>"$BOOTSTRAP_TRACE"
    ;;
  'eval '*) echo fixture-darwin-revision ;;
  'run github:nix-darwin/nix-darwin/fixture-darwin-revision#darwin-rebuild -- switch '*)
    [[ "${BOOTSTRAP_PRIVILEGED:-0}" == 1 && -z "${NIX_CONFIG:-}" ]]
    if [[ ! -e "$BOOTSTRAP_STORE" ]]; then
      echo 'private input unavailable: sudo dropped caller credentials' >&2
      exit 43
    fi
    echo privileged-switch >>"$BOOTSTRAP_TRACE"
    ;;
  *) echo "unexpected nix command: $*" >&2; exit 44 ;;
esac
SH
cat >"$scratch/bin/sudo" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
# Model sudo's default environment filtering; reject flags that weaken it.
[[ "$1" == /*/nix ]]
unset NIX_CONFIG
export BOOTSTRAP_PRIVILEGED=1
exec "$@"
SH
cat >"$scratch/bin/uname" <<'SH'
#!/usr/bin/env bash
echo Darwin
SH
chmod +x "$scratch/bin/"*

run_bootstrap() {
  local case_dir="$1" fetch_fail="$2"
  mkdir -p "$case_dir/home"
  : >"$case_dir/trace"
  env HOME="$case_dir/home" PATH="$scratch/bin:$PATH" \
    NIX_CONFIG='access-tokens = github.com=fixture-token' \
    BOOTSTRAP_TRACE="$case_dir/trace" BOOTSTRAP_STORE="$case_dir/store" \
    BOOTSTRAP_FETCH_FAIL="$fetch_fail" \
    bash "$ROOT/scripts/macos/bootstrap.sh" >"$case_dir/output" 2>&1
}

if ! run_bootstrap "$scratch/success" 0; then
  cat "$scratch/success/output" >&2
  echo 'not ok - authenticated cold bootstrap' >&2
  exit 1
fi
printf '%s\n' authenticated-fetch user-build privileged-switch >"$scratch/expected"
diff -u "$scratch/expected" "$scratch/success/trace"
[[ "$(readlink "$scratch/success/home/.dotfiles")" == "$ROOT" ]]
echo 'ok - caller primes cold store before credential-free privileged switch'

if run_bootstrap "$scratch/failure" 1; then
  echo 'not ok - failed private fetch must stop bootstrap' >&2
  exit 1
fi
printf '%s\n' authenticated-fetch >"$scratch/expected"
diff -u "$scratch/expected" "$scratch/failure/trace"
echo 'ok - failed private fetch never reaches privileged switch'
