# Pinned npm artifact; refresh with scripts/update-npm-tool.sh quota-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "quota-axi";
  version = "0.1.77";
  entryPoint = "dist/bin/quota-axi.js";
  hash = "sha256-QvSeu8BnRKYpQtIk3rptDtkdwKijJO/vg183nh3thCQ=";
  depsHash = "sha256-2TufiBQoc+eca9R7uSAMwMNRUQC38mGWN2BXzoJ0OcE=";
  description = "Report local AI provider quota windows";
  homepage = "https://github.com/kunchenguid/quota-axi";
}
