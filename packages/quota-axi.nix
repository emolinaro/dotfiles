# Pinned npm artifact; refresh with scripts/update-npm-tool.sh quota-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "quota-axi";
  version = "0.1.72";
  entryPoint = "dist/bin/quota-axi.js";
  hash = "sha256-oDToRqX/uaDRfui6mdJhCAEwOSH90CDdalaWAQLF068=";
  depsHash = "sha256-dJpQoqxlLoVvuN0fClqEl1WyP92WzQDXzYnjQCj1mFI=";
  description = "Report local AI provider quota windows";
  homepage = "https://github.com/kunchenguid/quota-axi";
}
