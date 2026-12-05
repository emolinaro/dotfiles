# Pinned npm artifact; refresh with scripts/update-npm-tool.sh tasks-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "tasks-axi";
  version = "0.2.6";
  entryPoint = "dist/bin/tasks-axi.js";
  hash = "sha256-kzQv5sga9RZpvYonP56ImjY0KISHc8yQe64fcak5Cdk=";
  depsHash = "sha256-EsdfVE57GD+OqUxtX+Jp4Db+T46GAvfcqp0L+f0Wg1Y=";
  description = "Manage a task backlog with dependencies and a ready queue";
  homepage = "https://github.com/kunchenguid/tasks-axi";
}
