# Pinned npm artifact; refresh with scripts/update-npm-tool.sh lavish-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "lavish-axi";
  version = "0.1.104";
  entryPoint = "dist/cli.mjs";
  hash = "sha256-MYvWaArLG0xJ/VYr5lZLZW1YjnAJaRYbvC6GYnMUS9U=";
  depsHash = "sha256-ze1/nBdvSBReaLkc2ctaTkQ3q8tCWHE2lHHtJQd7PJ8=";
  description = "Render agent responses as reviewable HTML artifacts";
  homepage = "https://github.com/kunchenguid/lavish-axi";
}
