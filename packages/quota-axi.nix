# Pinned npm artifact; refresh with scripts/update-npm-tool.sh quota-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "quota-axi";
  version = "0.1.78";
  entryPoint = "dist/bin/quota-axi.js";
  hash = "sha256-9diHigXngaAhAlOu3ORdvejrnXA6gHCK+bn2pRYdqDc=";
  depsHash = "sha256-3Nxzl8SaLWRDWMfVyfuZkthBrLSYZR+SotFwrNWvkhI=";
  description = "Report local AI provider quota windows";
  homepage = "https://github.com/kunchenguid/quota-axi";
}
