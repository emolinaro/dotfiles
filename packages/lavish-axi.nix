# Pinned npm artifact; refresh with scripts/update-npm-tool.sh lavish-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "lavish-axi";
  version = "0.1.102";
  entryPoint = "dist/cli.mjs";
  hash = "sha256-b7/4SzdLx6vmCY4vBbKsHoOT4EBiGjHjrhT4WNSd2HM=";
  depsHash = "sha256-KaAa4rM6fr5r7nqaK9NZPvDU1/x2jcQzbRYrNNha5q0=";
  description = "Render agent responses as reviewable HTML artifacts";
  homepage = "https://github.com/kunchenguid/lavish-axi";
}
