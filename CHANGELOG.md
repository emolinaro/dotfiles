# Changelog

All notable changes to these dotfiles are documented in this file.

## [0.6.0] - 2027-01-02

### v0.6.0: Highlights

- Home Manager installs [Pi Preview](https://github.com/emolinaro/pi-preview) on macOS and Linux. Start Pi with `pi --tui-mode fullscreen` and run `/preview README.md` to open a file beside the conversation.
- Pi and `pi-nono` share a 33% preview pane, persistent tabs, Git change markers, automatic image handling and Neovim integration. Use F6 to switch focus, F7/F8 to resize and F9/F10 to switch tabs.

### v0.6.0: Upgrade

If you already maintain a separate `~/.pi/agent/pi-preview.json`, move it to a backup before rebuilding so Home Manager can link the shared settings. Existing Pi Preview package registrations are preserved.

### v0.6.0: Other changes

- Keep Nix tools ahead of Cargo binaries in zsh.
- Refresh flake inputs and agent CLI packages, including gh-axi 0.1.59 and quota-axi 0.1.78.

## [0.5.0] - 2026-12-30

### Highlights

- Home Manager now installs Rust alongside Go on macOS and Linux. The pinned toolchain includes `rustc`, Cargo, Clippy, rustfmt and rust-analyzer. No Rustup setup is needed. See #47.
- Added `age` and Gitleaks on macOS, Linux and native Omarchy. See #46.
- Fixed the Omarchy Super+Return shortcut to open WezTerm through its desktop launcher.

### Other changes

- Raised the Treehouse worktree pool limit to 25 and the no-mistakes test agent working timeout to 180 minutes.
- Updated CLI tools and refreshed Nix package hashes.

[Full comparison](https://github.com/emolinaro/dotfiles/compare/v0.4.1...v0.5.0)

## [0.4.1] - 2026-12-11

### Fixed

- Configure Node.js to use the macOS CA bundle (`/etc/ssl/cert.pem`) so Pi
  can sign in with a ChatGPT subscription.

## [0.3.0] - 2026-12-09

Third release. The `em-skills` input follows the repository's default
branch like every other flake input, so an ordinary `nix flake update`
moves it; the release-tag pin and the update ritual that came with it
are gone.

### Changed

- The `em-skills` input is a plain `github:emolinaro/em-skills` input
  with no ref, the same shape the `superpowers` and `gstack` inputs used
  before this repository switched to em-skills, and still `flake = false`.
  `nix flake update` moves it to the current default-branch commit
  exactly like the other inputs, and `flake.lock` still records the exact
  revision each rebuild uses.
- README.md documents the input like any other: the tag-pin paragraph,
  the latest-release lookup, and the instructions to change the URL in
  `flake.nix` and run `nix flake update em-skills` against a tag are
  gone. A reader now sees that `nix flake update` moves this input
  like every other, and nothing else.

### Removed

- The `v0.2.0` tag pin on the `em-skills` input. The consequence is
  plain: a rebuild after `nix flake update` can pick up work from the
  em-skills default branch that is newer than the last published
  release.

## [0.2.0] - 2026-12-08

Second release. Agent workflow skills now come from the published
em-skills releases instead of the pinned superpowers and gstack
checkouts, one shared skill root serves every agent with a native
mirror for Claude Code, and a cold macOS bootstrap fetches the private
input as the invoking user before the privileged first switch.

### Changed

- Replaced the `gstack` and `superpowers` workflow inputs with a single
  `em-skills` input pinned to the published `v0.2.0` tag. The input is
  a source-only checkout in the Nix store: Home Manager discovers every
  `skills/` directory carrying a `SKILL.md` and links it directly, and
  an empty skill tree fails evaluation. The writable gstack checkout, its
  migration and setup steps, and the OpenCode superpowers plugin are
  gone; activation is plain Home Manager links into the locked source
  tree.
- Skills are served from one shared root, `~/.agents/skills`, which Pi,
  Codex, and OpenCode discover. Claude Code is the exception: it finds
  skills only in its own native root, so `runtime/em-skills.nix` links
  the same release tree again under `~/.claude/skills`.
- The five packaged Axi skills - `chrome-devtools-axi`, `gh-axi`,
  `lavish`, `quota-axi`, and `tasks-axi` - continue to ship inside
  their npm artifacts and stay linked from that install in
  `~/.agents/skills`, unchanged by this release.
- Updating em-skills means selecting a published release, not
  following a branch: change the tag in the input URL in `flake.nix`
  (currently `github:emolinaro/em-skills/v0.2.0`), run
  `nix flake update em-skills` with Nix credentials for the private
  repository in scope, and rebuild. An unqualified `nix flake update`
  retains the declared release tag instead of selecting a default-branch
  commit.
- The legacy scratch ignores survive the workflow removal:
  `.superpowers/` in `home/.config/git/ignore` and `docs/superpowers/`
  in `.gitignore` were dropped in an interim revision of this change
  and restored exactly as they were, so retired plan directories stay
  unstaged.
- OpenCode scans both the shared and the Claude root and logs
  duplicate skill-name warnings, although its catalog still contains
  one entry per skill. That noise is the accepted cost of keeping one
  shared catalog for Pi and Codex plus the native root Claude Code
  requires, rather than two copies of every skill.

### Fixed

- A cold macOS bootstrap no longer fails on the private input. The first
  `darwin-rebuild switch` runs under `sudo`, which drops the caller's
  `NIX_CONFIG`, so fetching `em-skills` there had no credentials.
  `bootstrap.sh` now primes the locked inputs and build outputs as
  the invoking user first - the same `nix_prime_store` step
  `rebuild.sh` uses, with no relaxation of sudo's environment
  filtering - and a failed fetch stops bootstrap before the privileged
  switch runs.

## [0.1.0] - 2026-12-08

First release. The repository configures macOS through nix-darwin and Home
Manager, and Linux homes on x86_64 and ARM64, from a single Nix flake. It
carries the packaged agent tooling, the skill linking that keeps agents and
their workflows together, and the maintenance scripts that keep rebuilds
and disk space under control.

### Added

- Nix flake with per-host and per-platform configuration: a nix-darwin
  configuration for macOS and Home Manager configurations for x86_64 and
  aarch64 Linux (with `ubuntu-*` aliases for machines provisioned before
  the targets became distro-neutral), each platform on its own pinned
  nixpkgs input and Linux agent CLIs on a separately pinned unstable
  input.
- macOS system defaults, Homebrew brews and casks under nix-homebrew, and
  the Nix daemon deliberately left outside the flake for the
  Determinate installer to own.
- Home Manager modules for shell, editor, and terminal tooling: Zsh with
  history autosuggestions and syntax highlighting, Git with delta, a
  starship prompt, fzf, and direnv, plus Neovim, tmux (resurrect,
  continuum, yank), WezTerm, the Hack Nerd Font, and the wider command
  line toolchain.
- WezTerm on Linux wrapped with the nixpkgs Mesa stack so the Nix binary
  never mixes in distro OpenGL libraries; macOS keeps the Homebrew cask.
- Agent CLIs packaged from their published npm artifacts
  (chrome-devtools-axi, gh-axi, lavish-axi, quota-axi, tasks-axi, gnhf)
  by `packages/npm-tool.nix`, which pins the tarball and the installed
  runtime dependency tree per tool; `update-npm-tool.sh` refreshes both
  pins for a single tool.
- Release packaged tools (no-mistakes, nono, treehouse) pinned by version
  and per-platform tarball hash, with `update-release.sh` to move one to a
  newer release.
- Agent skills linked under `~/.agents/skills`: the Axi skills ship inside
  the npm artifacts and are linked from the same install as the CLIs,
  `superpowers` is linked from its flake-pinned input, and `gstack` is
  cloned at the revision pinned in the flake and linked from that
  checkout.
- An agent sandbox: `claude-nono`, `codex-nono`, `opencode-nono`, and
  `pi-nono` run agents in isolated worktree and HOME environments
  defined by the registry in `runtime/nono-agents.nix` and the profiles
  under `home/.config/nono/profiles`.
- Shared agent instructions and per-agent configuration under `home/`,
  symlinked into the Claude, Codex, OpenCode, and Pi configuration
  locations, including the no-mistakes validation agent configuration in
  `home/.no-mistakes/config.yaml`.
- Standalone scripts at the repository root: `bootstrap.sh` installs
  Determinate Nix, links the checkout at `~/.dotfiles`, and runs the
  first switch; `rebuild.sh` primes the store as the invoking user and
  applies the configuration; `doctor.sh` reports daemon, substituter,
  and disk state and runs a bounded smoke test; `disk-usage.sh` and
  `disk-clean.sh` report and reclaim space; `nix-upgrade.sh` and
  `nix-prime.sh` handle daemon upgrades and store warming.
- Per-system flake checks for formatting, shell lint, packages, and the
  sandbox surface, aggregated by `nix build .#ci`, and a combined
  `nix fmt` that formats Nix and shell files.
