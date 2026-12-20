#!/usr/bin/env python3
"""Standalone Omarchy setup. No Nix. Preview by default; --apply changes this VM."""

import argparse
import base64
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
WEZTERM_ID = "org.wezfurlong.wezterm"
WEZTERM_KEY = "SUPER + RETURN"
PACKAGES = (
    "wezterm",
    "ttf-hack-nerd",
    "zsh",
    "zsh-autosuggestions",
    "zsh-syntax-highlighting",
    "age",
    "direnv",
    "git-delta",
    "gitleaks",
    "github-cli",
    "nodejs",
    "npm",
    "bash-language-server",
    "ruff",
    "shfmt",
    "uv",
)
AXI = {
    "chrome-devtools-axi": "chrome-devtools-axi",
    "gh-axi": "gh-axi",
    "lavish-axi": "lavish",
    "quota-axi": "quota-axi",
    "tasks-axi": "tasks-axi",
}


def require_outside_checkout(path):
    if path.parent.resolve().is_relative_to(REPO):
        raise ValueError(f"Refusing to write through a path into the checkout: {path}")


def backup(path):
    candidate = path.with_name(path.name + ".omarchy-backup")
    number = 0
    while candidate.exists() or candidate.is_symlink():
        number += 1
        candidate = path.with_name(f"{path.name}.omarchy-backup.{number}")
    print(f"  Back up {path} -> {candidate}")
    path.rename(candidate)


def publish(path, description, matches, prepare, apply, *, back_up_existing=True):
    require_outside_checkout(path)
    if matches():
        return
    print(f"{'Apply' if apply else 'Would apply'}: {path} <- {description}")
    if not apply:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        prepare(staged)
        if back_up_existing and (path.exists() or path.is_symlink()):
            backup(path)
        staged.rename(path)


def write_config(path, content, description, apply):
    def prepare(staged):
        staged.write_bytes(content)
        staged.chmod(0o600)

    publish(
        path,
        description,
        lambda: not path.is_symlink() and path.is_file() and path.read_bytes() == content,
        prepare,
        apply,
    )


def copy_config(source, path, apply):
    if source.is_dir():

        def matches():
            return (
                not path.is_symlink()
                and path.is_dir()
                and subprocess.run(
                    ["diff", "-qr", "--", str(source), str(path)],
                    stdout=subprocess.DEVNULL,
                    check=False,
                ).returncode
                == 0
            )

        publish(path, source, matches, lambda staged: shutil.copytree(source, staged), apply)
    else:
        write_config(path, source.read_bytes(), source, apply)


def link(path, source, apply, *, back_up_existing=True):
    publish(
        path,
        source,
        lambda: path.is_symlink() and path.resolve() == source.resolve(),
        lambda staged: staged.symlink_to(source),
        apply,
        back_up_existing=back_up_existing,
    )


def configure(apply):
    home = REPO / "home"
    config = home / ".config"
    for name in ("git/ignore", "herdr/config.toml", "nvim", "treehouse/config.toml"):
        copy_config(config / name, CONFIG / name, apply)
    copy_config(home / "AGENTS.md", HOME / ".agents/AGENTS.md", apply)
    copy_config(home / ".no-mistakes/config.yaml", HOME / ".no-mistakes/config.yaml", apply)
    copy_config(HERE / "zshrc", HOME / ".zshrc", apply)
    copy_config(HERE / "starship.toml", CONFIG / "starship.toml", apply)

    wezterm = (config / "wezterm/wezterm.lua").read_text()
    if wezterm.count("\nreturn config") != 1:
        raise ValueError("Expected one 'return config' in the repo's WezTerm config")
    wezterm = wezterm.replace(
        "\nreturn config", '\nconfig.default_prog = { "/usr/bin/zsh", "-l" }\n\nreturn config'
    )
    write_config(
        CONFIG / "wezterm/wezterm.lua", wezterm.encode(), "repo WezTerm config + Zsh", apply
    )

    tmux = (config / "tmux/tmux.conf").read_text().splitlines(keepends=True)
    # The stock tmux can load the keybindings and theme without the Nix-only plugins.
    tmux = "".join(
        line for line in tmux if not line.startswith("run-shell '~/.local/share/tmux/plugins/")
    )
    write_config(
        CONFIG / "tmux/tmux.conf", tmux.encode(), "repo tmux config (without Nix plugins)", apply
    )

    include = "dotfiles-omarchy.gitconfig"
    copy_config(HERE / "gitconfig", CONFIG / "git" / include, apply)
    git_config = CONFIG / "git/config"
    if git_config.exists():
        includes = subprocess.run(
            ["git", "config", "--file", str(git_config), "--get-all", "include.path"],
            text=True,
            capture_output=True,
            check=False,
        )
        if includes.returncode not in (0, 1):
            raise ValueError(f"Could not read {git_config}: {includes.stderr.strip()}")
        if include in includes.stdout.splitlines():
            return
    original = git_config.read_bytes() if git_config.exists() else b""
    content = original + f"\n[include]\n\tpath = {include}\n".encode()
    write_config(git_config, content, "existing Git config + dotfiles include", apply)


def configure_wezterm_launcher(apply):
    desktop = f"{WEZTERM_ID}.desktop"
    bindings = CONFIG / "hypr/bindings.lua"
    original = bindings.read_text() if bindings.exists() else ""
    marker = "-- WezTerm launcher (local Omarchy setup)"
    legacy = f'{marker}\no.bind("SUPER + Z", "WezTerm", {{ launch = "{desktop}" }})'
    content = re.sub(rf"(?m)^{re.escape(legacy)}(?:\n|$)", "", original)
    # Match the dock's GTK launcher. Only migrate our marked block.
    binding = f'o.rebind("{WEZTERM_KEY}", "WezTerm", {{ launch = "gtk-launch -- {desktop}" }})'
    for command in (desktop, "wezterm start --cwd ."):
        old_binding = f'o.rebind("{WEZTERM_KEY}", "WezTerm", {{ launch = "{command}" }})'
        content = re.sub(
            rf"(?m)^{re.escape(marker)}\n{re.escape(old_binding)}$",
            f"{marker}\n{binding}",
            content,
        )
    add_binding = binding not in content.splitlines()
    live = None
    if (add_binding or content != original) and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        probe = subprocess.run(
            ["hyprctl", "-j", "binds"], check=False, capture_output=True, text=True
        )
        if probe.returncode == 0:
            live = json.loads(probe.stdout)
    if add_binding:
        local_conflict = re.search(
            r"""(?im)^[ \t]*(?:o\.(?:re)?bind|hl\.bind)\s*\(\s*["']SUPER\s*\+?\s*RETURN["']""",
            content,
        )
        # Replace Omarchy's stock Terminal binding, not another action the user assigned.
        live_conflict = any(
            item["modmask"] == 64
            and item["key"].upper() == "RETURN"
            and item.get("description") != "Terminal"
            for item in live or []
        )
        if local_conflict or live_conflict:
            raise ValueError(f"{WEZTERM_KEY} has a custom binding; not replacing it")
        if content and not content.endswith("\n\n"):
            content += "\n" if content.endswith("\n") else "\n\n"
        content += f"{marker}\n{binding}\n"

    copy_config(HERE / desktop, DATA / "applications" / desktop, apply)
    if content != original:
        write_config(
            bindings,
            content.encode(),
            f"set {WEZTERM_KEY} to open WezTerm instead of the default terminal",
            apply,
        )
        if apply and live is not None:
            subprocess.run(["hyprctl", "reload"], check=True)
            errors = subprocess.check_output(["hyprctl", "configerrors"], text=True).strip()
            if errors:
                raise ValueError(
                    f"Hyprland reported config errors after adding the WezTerm binding:\n{errors}"
                )

    pins = subprocess.check_output(["omarchy", "dock", "pinned"], text=True).splitlines()
    if WEZTERM_ID not in pins:
        print(f"{'Pin' if apply else 'Would pin'}: WezTerm in the Omarchy dock")
        if apply:
            require_outside_checkout(HOME / ".config/omarchy/shell.json")
            subprocess.run(["omarchy", "dock", "pin", WEZTERM_ID], check=True)


def field(text, key):
    match = re.search(rf'^ *{key} = "([^"\n]+)";$', text, re.MULTILINE)
    if not match:
        raise ValueError(f"Missing {key} in the Nix package definition")
    return match[1]


def artifact(tool, skill):
    definition = (REPO / f"packages/{tool}.nix").read_text()
    version = field(definition, "version")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][\w.-]+)?", version):
        raise ValueError(f"Invalid pinned version for {tool}")
    if skill:
        name = field(definition, "pname")
        if name != tool:
            raise ValueError(f"Expected npm package {tool}, got {name}")
        entry = field(definition, "entryPoint")
        if not entry.startswith("dist/") or ".." in Path(entry).parts:
            raise ValueError(f"Invalid npm entry point for {tool}")
        url = f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz"
        return version, url, field(definition, "hash"), entry
    system = platform.machine()
    arch = {"aarch64": "arm64", "x86_64": "amd64"}.get(system)
    if not arch:
        raise ValueError(f"Unsupported CPU architecture: {system}")
    block = re.search(rf"(?ms)^    {system}-linux = \{{\n(.*?)^    \}};", definition)
    if not block:
        raise ValueError(f"No Linux/{system} pin for {tool}")
    url = (
        field(definition, "url")
        .replace("${version}", version)
        .replace("${release.os}", "linux")
        .replace("${release.arch}", arch)
    )
    if not url.startswith("https://github.com/") or "${" in url:
        raise ValueError(f"Invalid release URL for {tool}")
    return version, url, field(block[1], "hash"), None


def install_artifact(tool, url, digest, entry, skill, dest):
    require_outside_checkout(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        archive = Path(tmp) / "archive.tar.gz"
        staged = Path(tmp) / "install"
        staged.mkdir()
        with urlopen(url, timeout=60) as response, archive.open("wb") as output:
            if not response.url.startswith("https://"):
                raise ValueError(f"Insecure redirect for {tool}")
            shutil.copyfileobj(response, output)
        with archive.open("rb") as downloaded:
            if hashlib.file_digest(downloaded, "sha256").digest() != digest:
                raise ValueError(f"SHA-256 mismatch for {tool}; not installing it")
        with tarfile.open(archive, "r:gz") as tar:
            if entry:
                tar.extractall(staged, filter="data")
            else:
                members = [
                    member
                    for member in tar.getmembers()
                    if member.isfile() and member.name in (tool, f"./{tool}")
                ]
                if len(members) != 1:
                    raise ValueError(f"Expected one {tool} executable in the release archive")
                with tar.extractfile(members[0]) as source, (staged / tool).open("wb") as binary:
                    shutil.copyfileobj(source, binary)
        if entry:
            package = staged / "package"
            if (
                not (package / entry).is_file()
                or not (package / "skills" / skill / "SKILL.md").is_file()
            ):
                raise ValueError(f"Missing CLI or skill in {tool} archive")
            subprocess.run(
                ["npm", "install", "--omit=dev", "--ignore-scripts", "--no-audit", "--no-fund"],
                cwd=package,
                check=True,
            )
            command = shlex.quote(str(dest / "package" / entry))
            (staged / tool).write_text(f'#!/bin/sh\nexec /usr/bin/node {command} "$@"\n')
        (staged / tool).chmod(0o755)
        staged.rename(dest)


def ensure_basedpyright(apply):
    if all(shutil.which(command) for command in ("basedpyright", "basedpyright-langserver")):
        return
    print(f"{'Install' if apply else 'Would install'}: basedpyright via uv", flush=True)
    if apply:
        subprocess.run(["uv", "tool", "install", "basedpyright"], check=True)


def tools(apply):
    for tool, skill in {"no-mistakes": None, "treehouse": None, **AXI}.items():
        version, url, sri, entry = artifact(tool, skill)
        if not sri.startswith("sha256-"):
            raise ValueError(f"Missing SHA-256 pin for {tool}")
        digest = base64.b64decode(sri.removeprefix("sha256-"), validate=True)
        if len(digest) != 32:
            raise ValueError(f"Invalid SHA-256 pin for {tool}")
        dest = DATA / "omarchy-dotfiles" / tool / f"{version}-{digest.hex()}"
        if not (dest / tool).is_file():
            print(f"{'Install' if apply else 'Would install'}: {tool} {version}")
            if apply:
                install_artifact(tool, url, digest, entry, skill, dest)
        link(HOME / ".local/bin" / tool, dest / tool, apply)
        if skill:
            link(HOME / ".agents/skills" / skill, dest / "package/skills" / skill, apply)


def em_skills_pin():
    lock = json.loads((REPO / "flake.lock").read_text())
    try:
        node = lock["nodes"][lock["root"]]["inputs"]["em-skills"]
        locked = lock["nodes"][node]["locked"]
        owner, repo, revision = (locked[key] for key in ("owner", "repo", "rev"))
    except (KeyError, TypeError) as error:
        raise ValueError("Missing GitHub em-skills pin in flake.lock") from error
    if (
        locked.get("type") != "github"
        or not re.fullmatch(r"[0-9a-f]{40}", revision)
        or not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", part) for part in (owner, repo))
    ):
        raise ValueError("Invalid GitHub em-skills pin in flake.lock")
    return f"https://github.com/{owner}/{repo}.git", revision


def discover_em_skills(checkout):
    skills_root = checkout / "skills"
    skills = sorted(
        manifest.parent
        for manifest in skills_root.glob("*/SKILL.md")
        if manifest.is_file() and not manifest.parent.is_symlink()
    )
    if not skills:
        raise ValueError(f"No directories containing SKILL.md under {skills_root}")
    return skills


def fetch_em_skills(url, revision, dest):
    require_outside_checkout(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        repo = Path(tmp) / "repo.git"
        archive = Path(tmp) / "skills.tar"
        staged = Path(tmp) / "source"
        subprocess.run(["git", "init", "--quiet", "--bare", "--template=", repo], check=True)
        git = [
            "git",
            "--git-dir",
            repo,
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "credential.helper=",
        ]
        subprocess.run(
            [
                *git,
                "fetch",
                "--quiet",
                "--depth=1",
                "--no-tags",
                "--no-recurse-submodules",
                url,
                revision,
            ],
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            check=True,
        )
        fetched = subprocess.check_output(
            [*git, "rev-parse", "--verify", "FETCH_HEAD^{commit}"], text=True
        ).strip()
        if fetched != revision:
            raise ValueError(f"Wanted em-skills commit {revision}, got {fetched}")
        subprocess.run(
            [*git, "archive", "--format=tar", f"--output={archive}", revision], check=True
        )
        with tarfile.open(archive, "r:") as tar:
            tar.extractall(staged, filter="data")
        discover_em_skills(staged)
        staged.rename(dest)


def em_skills(apply):
    url, revision = em_skills_pin()
    cache = DATA / "omarchy-dotfiles/em-skills"
    dest = cache / revision
    roots = (HOME / ".agents/skills", HOME / ".claude/skills")
    if not dest.is_dir():
        print(f"{'Fetch' if apply else 'Would fetch'}: em-skills at {revision}")
        if not apply:
            print("Would link em-skills in " + " and ".join(map(str, roots)))
            return
        fetch_em_skills(url, revision, dest)

    skills = {path.name: path for path in discover_em_skills(dest)}

    def managed(path):
        if not path.is_symlink():
            return False
        source = path.readlink()
        return (
            source.parent.name == "skills"
            and source.parent.parent.parent == cache
            and re.fullmatch(r"[0-9a-f]{40}", source.parent.parent.name)
            and source.name == path.name
        )

    for root in roots:
        for name, skill in skills.items():
            target = root / name
            ours = managed(target)
            if not ours and (target.exists() or target.is_symlink()):
                print(f"Keep existing skill: {target}")
                continue
            # Previous checkouts remain in the cache. Don't create backup skill links
            # in an agent's search path, where they would be discovered a second time.
            link(target, skill, apply, back_up_existing=not ours)
        if root.is_dir():
            for path in sorted(root.iterdir()):
                if path.name not in skills and managed(path):
                    require_outside_checkout(path)
                    print(f"{'Remove' if apply else 'Would remove'} stale em-skills link: {path}")
                    if apply:
                        path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="apply instead of previewing")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--em-skills-only", action="store_true", help="leave packages and app configs alone"
    )
    mode.add_argument(
        "--wezterm-launcher-only",
        action="store_true",
        help="update only the existing WezTerm launcher, shortcut, and dock pin",
    )
    args = parser.parse_args()
    try:
        if platform.system() != "Linux" or platform.freedesktop_os_release().get("ID") != "omarchy":
            raise ValueError("This script only supports Omarchy")
        if args.apply and os.geteuid() == 0:
            raise ValueError("Run as the target desktop user, not as root")
        if args.em_skills_only:
            em_skills(args.apply)
        elif args.wezterm_launcher_only:
            configure_wezterm_launcher(args.apply)
        else:
            print(
                f"{'Ensuring' if args.apply else 'Would ensure'} native packages: {' '.join(PACKAGES)}",
                flush=True,
            )
            if args.apply:
                subprocess.run(["omarchy", "pkg", "add", *PACKAGES], check=True)
            ensure_basedpyright(args.apply)
            tools(args.apply)
            em_skills(args.apply)
            configure(args.apply)
            configure_wezterm_launcher(args.apply)

        if not args.apply:
            print("Preview only. Pass --apply to make these changes.")
        elif args.em_skills_only:
            print("Done. Restart any running agent sessions to load em-skills.")
        elif args.wezterm_launcher_only:
            print("Done. Open WezTerm with Super+Return.")
        else:
            print("Done. Open WezTerm with Super+Return and reload Herdr.")
    except (OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
