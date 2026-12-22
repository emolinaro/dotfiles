# Pinned npm artifact; refresh with scripts/update-npm-tool.sh gh-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "gh-axi";
  version = "0.1.55";
  entryPoint = "dist/bin/gh-axi.js";
  hash = "sha256-ogD2/iyDpAt9pqWm2gerXVaYwJIirGTgz9ckbHfMxc0=";
  depsHash = "sha256-DxoM04/DQnLCRAm5BMgU+vMGYkOJpKB7idXudQ27+4U=";
  description = "GitHub operations across issues, pull requests, workflows and releases";
  homepage = "https://github.com/kunchenguid/gh-axi";
}
