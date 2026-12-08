# Changelog

All notable changes to these dotfiles are documented in this file.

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
