# Pinned npm artifact; refresh with scripts/update-npm-tool.sh gh-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "gh-axi";
  version = "0.1.53";
  entryPoint = "dist/bin/gh-axi.js";
  hash = "sha256-qhdvZdF+4Gc1rBUQLhpzdqFZauf3I0BSP8x73yBg5sw=";
  depsHash = "sha256-1O6nTBAS2UPHND7ys7og5c3bTTpXWJS9raA36iiekEs=";
  description = "GitHub operations across issues, pull requests, workflows and releases";
  homepage = "https://github.com/kunchenguid/gh-axi";
}
