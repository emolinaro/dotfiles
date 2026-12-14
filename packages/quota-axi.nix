# Pinned npm artifact; refresh with scripts/update-npm-tool.sh quota-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "quota-axi";
  version = "0.1.74";
  entryPoint = "dist/bin/quota-axi.js";
  hash = "sha256-hrWRG0ELUVJccwkK3LyCDjEMUALGPio9Pq3wkCNDLSw=";
  depsHash = "sha256-kM1Gub0+g5ZDCheI+mHlEUFQTQF95lQo2oW+JHJdp9g=";
  description = "Report local AI provider quota windows";
  homepage = "https://github.com/kunchenguid/quota-axi";
}
