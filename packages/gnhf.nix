# Pinned npm artifact; refresh with scripts/update-npm-tool.sh gnhf
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "gnhf";
  version = "0.1.55";
  entryPoint = "dist/cli.mjs";
  hash = "sha256-yunZY8DK5nSStcje/uBQwkJLS6aSOHoGsGR2gIrlAaE=";
  depsHash = "sha256-X7pMS1QlJYseGoBSmsWp7yef3kbsq4pNC/VrQgMEaKQ=";
  description = "Give coding agents a verification loop they must satisfy";
  homepage = "https://github.com/kunchenguid/gnhf";
}
