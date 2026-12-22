# Pinned npm artifact; refresh with scripts/update-npm-tool.sh quota-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "quota-axi";
  version = "0.1.75";
  entryPoint = "dist/bin/quota-axi.js";
  hash = "sha256-cotvUequva1TobE1KpP9dluIh7fgM3Az/bjGPnMJTDc=";
  depsHash = "sha256-9Icp4LW7Ukqe1pRlzZ7ljVR+OIFnWiMvXgprsRIlvNc=";
  description = "Report local AI provider quota windows";
  homepage = "https://github.com/kunchenguid/quota-axi";
}
