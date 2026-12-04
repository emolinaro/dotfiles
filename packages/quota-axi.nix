# Pinned npm artifact; refresh with scripts/update-npm-tool.sh quota-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "quota-axi";
  version = "0.1.71";
  entryPoint = "dist/bin/quota-axi.js";
  hash = "sha256-+q5UlKni+gYT5p5ZGdlqSb44g/1Ghifijsgf9kTnxx8=";
  depsHash = "sha256-0ZT6BRcCN1XaGvTx3zAqZzgxir1uYwGPxTv4qzNP2TU=";
  description = "Report local AI provider quota windows";
  homepage = "https://github.com/kunchenguid/quota-axi";
}
