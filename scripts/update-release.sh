#!/usr/bin/env bash
# Update a pinned GitHub release to a newer version.
#
# Usage:
#   update-release.sh <tool> [version]
#
# <tool> names one of two pin shapes:
#   - a package file in packages/ that pins GitHub release tarballs (for example
#     no-mistakes, treehouse, or nono), or
#   - a flake input in flake.nix whose github url is pinned to a release tag
#     (for example em-skills).
#
# For a package the script resolves the latest release, or uses the requested
# version, prefetches every platform tarball with `nix store prefetch-file`,
# and rewrites the pinned version and hashes in packages/<tool>.nix in place.
# For a flake input it resolves the requested tag (the newest release by
# default), verifies that the tag exists and that its commit is an ancestor of
# the repository's default branch, rewrites the one pinned url line in flake.nix,
# and runs `nix flake update <input>` to move flake.lock.
#
# Review the printed diff afterwards and run ./rebuild.sh to apply.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

usage() {
  echo "Usage: update-release.sh <tool> [version]" >&2
  echo "  tool     package in packages/, e.g. no-mistakes, treehouse, nono;" >&2
  echo "           or a flake input pinned to a release tag, e.g. em-skills" >&2
  echo "  version  optional exact version (leading v is ignored);" >&2
  echo "           defaults to the latest GitHub release" >&2
}

if [[ $# -lt 1 || $# -gt 2 ]]; then
  usage
  exit 1
fi

tool="$1"
requested_version="${2:-}"
nix_file="$ROOT/packages/$tool.nix"
flake_nix="$ROOT/flake.nix"

# sed -i differs between GNU sed and BSD sed; pick the right spelling.
sed_inplace() {
  if sed --version >/dev/null 2>&1; then
    sed -i "$@"
  else
    sed -i '' "$@"
  fi
}

require_commands() {
  local cmd
  for cmd in curl jq nix; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
      echo "Error: required command not on PATH: $cmd" >&2
      exit 1
    fi
  done
}

# --- Flake input path ---------------------------------------------------------
#
# Flake inputs are declared inside the `inputs = { ... }` block of flake.nix,
# either as `name = { url = "..."; };` or as `name.url = "...";`. Both helpers
# below understand exactly those two forms and never look outside the inputs
# block, so attribute sets in outputs cannot be mistaken for inputs.

# Print "<line number>\t<url>" describing where flake.nix declares the url of
# input $1, or return nonzero when no such input exists.
find_flake_input() {
  local name="$1"
  [[ -f "$flake_nix" ]] || return 1
  awk -v name="$name" '
    {
      line = $0
      # Comments cannot open or close blocks, so strip them before counting.
      code = line
      sub(/#.*/, "", code)
      if (!in_inputs) {
        if (code ~ /^[[:space:]]*inputs[[:space:]]*=[[:space:]]*\{/) {
          in_inputs = 1
          depth = gsub(/\{/, "{", code) - gsub(/\}/, "}", code)
        }
        next
      }
      depth += gsub(/\{/, "{", code) - gsub(/\}/, "}", code)
      if (depth <= 0)
        exit 1
      if (in_block) {
        if (line ~ /^[[:space:]]*url[[:space:]]*=/) {
          if (match(line, /"[^"]*"/)) {
            print NR "\t" substr(line, RSTART + 1, RLENGTH - 2)
            found = 1
            exit 0
          }
        } else if (line ~ /^[[:space:]]*\}/) {
          in_block = 0
        }
        next
      }
      if (line ~ "^[[:space:]]*" name "\\.url[[:space:]]*=") {
        if (match(line, /"[^"]*"/)) {
          print NR "\t" substr(line, RSTART + 1, RLENGTH - 2)
          found = 1
          exit 0
        }
      } else if (line ~ "^[[:space:]]*" name "[[:space:]]*=[[:space:]]*\\{[[:space:]]*$") {
        in_block = 1
      }
    }
    END {
      if (!found)
        exit 1
    }
  ' "$flake_nix"
}

# Print the name of every input declared in flake.nix's inputs block.
list_flake_inputs() {
  [[ -f "$flake_nix" ]] || return 0
  awk '
    {
      line = $0
      code = line
      sub(/#.*/, "", code)
      if (!in_inputs) {
        if (code ~ /^[[:space:]]*inputs[[:space:]]*=[[:space:]]*\{/) {
          in_inputs = 1
          depth = gsub(/\{/, "{", code) - gsub(/\}/, "}", code)
        }
        next
      }
      depth += gsub(/\{/, "{", code) - gsub(/\}/, "}", code)
      if (depth <= 0)
        exit 0
      if (line ~ /^[[:space:]]*[A-Za-z0-9_-]+\.url[[:space:]]*=/) {
        name = line
        sub(/^[[:space:]]*/, "", name)
        sub(/\.url.*/, "", name)
        print name
      } else if (line ~ /^[[:space:]]*[A-Za-z0-9_-]+[[:space:]]*=[[:space:]]*\{[[:space:]]*$/) {
        name = line
        sub(/^[[:space:]]*/, "", name)
        sub(/[[:space:]]*=.*/, "", name)
        print name
      }
    }
  ' "$flake_nix"
}

# Shared state for the GitHub API helpers: the repository being updated plus
# the status code and body of the last API response.
owner=""
repo=""
github_api_code=""
github_api_body=""

# Fetch one GitHub API path. On success the JSON body is left in
# $github_api_body. On failure return 1 with $github_api_code holding the
# HTTP status (empty when the request itself failed).
github_api() {
  local path="$1" raw
  github_api_code=""
  if ! raw="$(curl -sSL -w '\n%{http_code}' "https://api.github.com$path")"; then
    return 1
  fi
  github_api_code="${raw##*$'\n'}"
  github_api_body="${raw%$'\n'*}"
  [[ "$github_api_code" == "200" ]]
}

# Report the last github_api failure against $owner/$repo and exit.
api_fail() {
  local what="$1"
  if [[ -z "$github_api_code" ]]; then
    echo "Error: cannot reach the GitHub API for $owner/$repo ($what)" >&2
  else
    echo "Error: GitHub API $what for $owner/$repo failed (HTTP $github_api_code)" >&2
  fi
  exit 1
}

# Resolve tag $1 to the commit it points at and leave it in $tag_commit.
# Return nonzero with $github_api_code set (404 when the tag is missing).
load_tag_commit() {
  local tag="$1" obj_type obj_sha
  if ! github_api "/repos/$owner/$repo/git/ref/tags/${tag//\//%2F}"; then
    return 1
  fi
  obj_type="$(jq -r '.object.type // empty' <<<"$github_api_body")"
  obj_sha="$(jq -r '.object.sha // empty' <<<"$github_api_body")"
  if [[ -z "$obj_type" || -z "$obj_sha" ]]; then
    github_api_code="malformed"
    return 1
  fi
  if [[ "$obj_type" == "tag" ]]; then
    # Annotated tag: the ref points at the tag object, not at the commit.
    if ! github_api "/repos/$owner/$repo/git/tags/$obj_sha"; then
      github_api_code="malformed"
      return 1
    fi
    obj_sha="$(jq -r '.object.sha // empty' <<<"$github_api_body")"
    if [[ -z "$obj_sha" ]]; then
      github_api_code="malformed"
      return 1
    fi
  fi
  tag_commit="$obj_sha"
}

# Update the flake input $tool declared on line $pin_line with url $pin_url.
# Verifies the target tag against the upstream repository's default branch
# before touching anything, rewrites the single pinned url line, and refreshes
# flake.lock. Exits on both success and refusal.
update_flake_input() {
  local url rest query
  local current_tag current_commit new_tag new_commit new_url
  local default_branch comparison locked_rev

  require_commands

  # --- Read the pinned structure from the flake input -------------------------

  url="$pin_url"
  case "$url" in
    github:*)
      rest="${url#github:}"
      owner="${rest%%/*}"
      if [[ -z "$owner" || "$owner" == "$rest" ]]; then
        echo "Error: malformed github url for flake input $tool: $url" >&2
        exit 1
      fi
      rest="${rest#*/}"
      repo="${rest%%/*}"
      if [[ -z "$repo" ]]; then
        echo "Error: malformed github url for flake input $tool: $url" >&2
        exit 1
      fi
      if [[ "$repo" == "$rest" ]]; then
        # No ref at all: the input tracks the default branch.
        echo "Error: flake input $tool is not pinned to a release tag: $url" >&2
        exit 1
      fi
      current_tag="${rest#*/}"
      ;;
    *)
      echo "Error: flake input $tool does not use a github url: $url" >&2
      exit 1
      ;;
  esac

  # A github url may carry query parameters (for example ?dir=); resolve the tag
  # from the ref alone but keep the parameters through the rewrite.
  query=""
  if [[ "$current_tag" == *\?* ]]; then
    query="?${current_tag#*\?}"
    current_tag="${current_tag%%\?*}"
  fi

  if ! load_tag_commit "$current_tag"; then
    if [[ "$github_api_code" == "404" ]]; then
      echo "Error: flake input $tool is not pinned to a release tag: $url" >&2
    else
      api_fail "tag lookup"
    fi
    exit 1
  fi
  current_commit="$tag_commit"

  # --- Resolve the target tag ------------------------------------------------

  if [[ -n "$requested_version" ]]; then
    # Mirror the current pin's tag spelling so "v3.0.0" and "3.0.0" both work.
    new_tag="${requested_version#v}"
    case "$current_tag" in
      v*) new_tag="v$new_tag" ;;
    esac
  else
    echo "==> Resolving the latest release of $owner/$repo"
    if ! github_api "/repos/$owner/$repo/releases/latest"; then
      api_fail "release lookup"
    fi
    new_tag="$(jq -r '.tag_name // empty' <<<"$github_api_body")"
    if [[ -z "$new_tag" ]]; then
      echo "Error: no published release found for $owner/$repo" >&2
      exit 1
    fi
  fi

  if ! load_tag_commit "$new_tag"; then
    if [[ "$github_api_code" == "404" ]]; then
      echo "Error: no such tag in $owner/$repo: $new_tag" >&2
    else
      api_fail "tag lookup"
    fi
    exit 1
  fi
  new_commit="$tag_commit"

  # --- Verify the tag sits on the default branch --------------------------------

  if ! github_api "/repos/$owner/$repo"; then
    api_fail "repository lookup"
  fi
  default_branch="$(jq -r '.default_branch // empty' <<<"$github_api_body")"
  if [[ -z "$default_branch" ]]; then
    echo "Error: no default branch found for $owner/$repo" >&2
    exit 1
  fi

  if ! github_api "/repos/$owner/$repo/compare/$default_branch...$new_commit"; then
    api_fail "branch comparison"
  fi
  comparison="$(jq -r '.status // empty' <<<"$github_api_body")"
  if [[ -z "$comparison" ]]; then
    echo "Error: malformed branch comparison response for $owner/$repo" >&2
    exit 1
  fi
  case "$comparison" in
    behind | identical) ;;
    *)
      echo "Error: $tool tag $new_tag (commit $new_commit) is not an ancestor of the default branch $default_branch of $owner/$repo" >&2
      exit 1
      ;;
  esac

  # --- Skip or refresh when the pin already matches -----------------------------------

  locked_rev=""
  if [[ -f "$ROOT/flake.lock" ]]; then
    locked_rev="$(jq -r --arg input "$tool" '.nodes[$input].locked.rev // empty' "$ROOT/flake.lock" 2>/dev/null || true)"
  fi

  if [[ "$new_tag" == "$current_tag" ]]; then
    if [[ -n "$locked_rev" && "$locked_rev" == "$current_commit" ]]; then
      echo "$tool is already pinned at $current_tag; nothing to do."
      exit 0
    fi
    echo "==> $tool is already pinned at $current_tag; refreshing flake.lock"
  else
    echo "==> Updating $tool from $current_tag to $new_tag"
  fi

  # --- Rewrite the one url line ----------------------------------------------------

  if [[ "$new_tag" != "$current_tag" ]]; then
    new_url="github:$owner/$repo/$new_tag$query"
    sed_inplace "${pin_line}s|$pin_url|$new_url|" "$flake_nix"
    if ! sed -n "${pin_line}p" "$flake_nix" | grep -qF "\"$new_url\""; then
      echo "Error: failed to rewrite the url in $flake_nix" >&2
      exit 1
    fi
  fi

  # --- Refresh flake.lock --------------------------------------------------------------

  echo "==> Refreshing flake.lock"
  if ! nix flake update "$tool" --flake "$ROOT"; then
    # Leave nothing behind when the lock cannot be refreshed.
    if [[ "$new_tag" != "$current_tag" ]]; then
      sed_inplace "${pin_line}s|$new_url|$pin_url|" "$flake_nix"
    fi
    echo "Error: nix flake update failed for input $tool" >&2
    exit 1
  fi

  if [[ "$new_tag" == "$current_tag" ]]; then
    echo "==> $tool lock refreshed at $new_tag"
  else
    echo "==> $tool updated to $new_tag"
  fi
  echo
  if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git -C "$ROOT" diff -- flake.nix flake.lock || true
  fi
  echo "Resolved commit for $new_tag: $new_commit"
  echo "Next: review the diff above, then run ./rebuild.sh to apply."
}

if [[ ! -f "$nix_file" ]]; then
  # Not a packages/ pin: fall through to a flake input pinned to a release tag.
  if pin_record="$(find_flake_input "$tool")"; then
    pin_line="${pin_record%%$'\t'*}"
    pin_url="${pin_record#*$'\t'}"
    update_flake_input
    exit 0
  fi
  echo "Error: no such package file: $nix_file" >&2
  echo "Error: no such flake input: $tool" >&2
  echo "Packages: $(find "$ROOT/packages" -name '*.nix' -exec basename {} .nix \; | tr '\n' ' ')" >&2
  echo "Flake inputs: $(list_flake_inputs | tr '\n' ' ')" >&2
  exit 1
fi

require_commands

# --- Read the pinned structure from packages/<tool>.nix ----------------------

current_version="$(sed -n 's/^[[:space:]]*version = "\([^"]*\)";$/\1/p' "$nix_file" | head -n 1)"
if [[ -z "$current_version" ]]; then
  echo "Error: no pinned version found in $nix_file" >&2
  exit 1
fi

url_template="$(sed -n 's/^[[:space:]]*url = "\([^"]*\)";$/\1/p' "$nix_file" | head -n 1)"
if [[ -z "$url_template" ]]; then
  echo "Error: no release URL template found in $nix_file" >&2
  exit 1
fi

case "$url_template" in
  https://github.com/*) ;;
  *)
    echo "Error: $nix_file does not fetch a GitHub release: $url_template" >&2
    exit 1
    ;;
esac

github_path="${url_template#https://github.com/}"
owner="${github_path%%/*}"
repo="${github_path#*/}"
repo="${repo%%/*}"

# --- Resolve the target version ----------------------------------------------

if [[ -n "$requested_version" ]]; then
  new_version="${requested_version#v}"
else
  echo "==> Resolving the latest release of $owner/$repo"
  if ! tag="$(
    curl -fsSL "https://api.github.com/repos/$owner/$repo/releases/latest" |
      jq -r '.tag_name // empty'
  )"; then
    echo "Error: failed to query the GitHub API for $owner/$repo" >&2
    exit 1
  fi
  if [[ -z "$tag" ]]; then
    echo "Error: no published release found for $owner/$repo" >&2
    exit 1
  fi
  new_version="${tag#v}"
fi

if [[ "$new_version" == "$current_version" ]]; then
  echo "$tool is already pinned at $current_version; nothing to do."
  exit 0
fi

echo "==> Updating $tool from $current_version to $new_version"

# --- Prefetch every platform tarball ------------------------------------------

# Rows of "<system> <key> <value>" in file order. Every platform block lists
# its naming keys (os/arch or target) before its hash, so the hash row is the
# trigger to prefetch that platform with the values collected so far.
rows="$(
  awk '
    {
      line = $0
      gsub(/^[ \t]+|[ \t]+$/, "", line)
      if (line ~ /^(aarch64-darwin|x86_64-darwin|aarch64-linux|x86_64-linux) = \{/) {
        split(line, parts, " ")
        sys = parts[1]
      } else if (sys != "" && line ~ /^(os|arch|target|hash) = "[^"]*";$/) {
        split(line, parts, "\"")
        key = parts[1]
        gsub(/[ \t=]/, "", key)
        print sys, key, parts[2]
      }
    }
  ' "$nix_file"
)"

if [[ -z "$rows" ]]; then
  echo "Error: no platform release entries found in $nix_file" >&2
  exit 1
fi

# "<system> <old hash> <new hash>" rows for the rewrite below.
updates=""
cur_sys=""
cur_os=""
cur_arch=""
cur_target=""

while read -r sys key value; do
  if [[ "$sys" != "$cur_sys" ]]; then
    cur_sys="$sys"
    cur_os=""
    cur_arch=""
    cur_target=""
  fi
  case "$key" in
    os) cur_os="$value" ;;
    arch) cur_arch="$value" ;;
    target) cur_target="$value" ;;
    hash)
      url="$url_template"
      url="${url//\$\{version\}/$new_version}"
      url="${url//\$\{release\.os\}/$cur_os}"
      url="${url//\$\{release\.arch\}/$cur_arch}"
      url="${url//\$\{release\.target\}/$cur_target}"
      echo "==> $sys: prefetching ${url##*/}"
      if ! new_hash="$(nix store prefetch-file --json "$url" | jq -r .hash)"; then
        echo "Error: prefetch failed for $sys" >&2
        echo "       $url" >&2
        exit 1
      fi
      if [[ -z "$new_hash" || "$new_hash" == "null" ]]; then
        echo "Error: no hash returned for $sys" >&2
        echo "       $url" >&2
        exit 1
      fi
      updates+="$sys $value $new_hash"$'\n'
      ;;
  esac
done <<<"$rows"

if [[ -z "$updates" ]]; then
  echo "Error: no platform hashes found in $nix_file" >&2
  exit 1
fi

# --- Rewrite the pinned version and hashes ------------------------------------

sed_inplace "s|version = \"$current_version\";|version = \"$new_version\";|" "$nix_file"
if ! grep -Fq "version = \"$new_version\";" "$nix_file"; then
  echo "Error: failed to rewrite the version in $nix_file" >&2
  exit 1
fi

while read -r sys old_hash new_hash; do
  [[ -n "$sys" ]] || continue
  sed_inplace "s|$old_hash|$new_hash|" "$nix_file"
  if ! grep -Fq "$new_hash" "$nix_file"; then
    echo "Error: failed to rewrite the $sys hash in $nix_file" >&2
    exit 1
  fi
done <<<"$updates"

echo "==> $tool updated to $new_version"
echo
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git -C "$ROOT" diff -- "packages/$tool.nix" || true
fi
echo "Next: review the diff above, then run ./rebuild.sh to apply."
