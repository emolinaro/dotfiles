# Native Omarchy setup

Run this from the dotfiles checkout in your Omarchy desktop session, as your desktop user. It expects Omarchy 4's Lua-based Hyprland configuration and Python 3.12 or newer. It was tested on ARM64. Do not run `bootstrap.sh` for this setup.

Before applying, review the identity in [`gitconfig`](gitconfig). The setup includes that file after your existing Omarchy Git config, so its name and email take precedence over values already in that file. It does not sign you in to GitHub.

```sh
./scripts/omarchy/setup.py          # Preview; no installs or config writes
./scripts/omarchy/setup.py --apply  # Apply and back up any replaced files
```

Rerun the same script after updating the repo. It copies app configs so writes from Neovim or other apps cannot dirty the checkout. The Git, Starship, and Zsh files here mirror the settings in `home.nix`; update these local copies if you change those settings upstream. Git keeps its Omarchy config and includes the local settings afterward. Backups are next to the files they replace, with an `.omarchy-backup` suffix.

WezTerm opens Zsh. **Super+Return** (Command+Return on a Mac keyboard) opens WezTerm instead of Omarchy's stock Terminal shortcut. The setup removes the old **Super+Z** binding it previously installed, but leaves personal shortcuts, Omarchy's default terminal setting, and dock visibility alone. WezTerm remains searchable in Apps, and clicking its pinned dock icon opens a new window.

To update just the WezTerm launcher, shortcut, and pin without reinstalling packages or reapplying your other configs:

```sh
./scripts/omarchy/setup.py --wezterm-launcher-only --apply
```

The setup installs `direnv` and enables its Zsh hook, matching the Nix setup. Open a new Zsh shell after applying. Run `direnv allow` only in projects whose `.envrc` you trust.

For Neovim's Bash and Python support, the setup installs `bash-language-server`, `shfmt`, and `ruff` through Omarchy. It uses `uv tool install basedpyright` if the Python checker or its language server is missing. To update a uv-managed copy later, run `uv tool upgrade basedpyright`.

Run `omarchy restart herdr` to reload Herdr if it is already running. tmux gets the repo keybindings and theme without the Nix-only plugins.

Treehouse, `no-mistakes`, and the five Axi CLIs use the versions and archive SHA-256 pins in `packages/`. Axi runtime dependencies are installed with npm without lifecycle scripts; their Nix dependency-tree hashes are not used in this native setup. The Axi skills are installed alongside Omarchy's own skills. This setup does not install `nono` or change Docker.

The setup also fetches the exact `em-skills` commit in `flake.lock` without Nix. It links each skill into `~/.agents/skills` for Pi, Codex, and OpenCode, and into `~/.claude/skills` for Claude Code. Updating the pin and rerunning the setup updates those links without overwriting existing Omarchy, Axi, or personal skills. To update just `em-skills`, use `./scripts/omarchy/setup.py --em-skills-only --apply`. Restart running agent sessions after applying.

Use `omarchy update` for native package updates. Pull this repo and rerun the setup to pick up dotfile changes and revised tool or skill pins.
