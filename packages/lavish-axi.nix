# Pinned npm artifact; refresh with scripts/update-npm-tool.sh lavish-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "lavish-axi";
  version = "0.1.100";
  entryPoint = "dist/cli.mjs";
  hash = "sha256-YzTdhN3ly4O7S/B5CK8Lbnb9Rrng1Z6PQMlAWdLO+SM=";
  depsHash = "sha256-aZoySW0WlcDP3aaIcWn5F7FSMssb6kW29GzVx25e4lY=";
  description = "Render agent responses as reviewable HTML artifacts";
  homepage = "https://github.com/kunchenguid/lavish-axi";
}
