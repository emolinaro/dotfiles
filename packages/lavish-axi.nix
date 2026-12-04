# Pinned npm artifact; refresh with scripts/update-npm-tool.sh lavish-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "lavish-axi";
  version = "0.1.100";
  entryPoint = "dist/cli.mjs";
  hash = "sha256-YzTdhN3ly4O7S/B5CK8Lbnb9Rrng1Z6PQMlAWdLO+SM=";
  depsHash = "sha256-e4E2DEMBgzMroq+7N3XTPm/xEvib+MrNzLNrhuT5a4k=";
  description = "Render agent responses as reviewable HTML artifacts";
  homepage = "https://github.com/kunchenguid/lavish-axi";
}
