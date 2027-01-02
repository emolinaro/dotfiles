# Pinned npm artifact; refresh with scripts/update-npm-tool.sh gh-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "gh-axi";
  version = "0.1.59";
  entryPoint = "dist/bin/gh-axi.js";
  hash = "sha256-YD9kLnp2yl26rb/LC/a2J5diHX3ydW4cQY+UxgEKM18=";
  depsHash = "sha256-fzu/GjsrIOQNtgJmmirc2Wt68K2arXegF0dmiax7Hm0=";
  description = "GitHub operations across issues, pull requests, workflows and releases";
  homepage = "https://github.com/kunchenguid/gh-axi";
}
