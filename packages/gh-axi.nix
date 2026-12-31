# Pinned npm artifact; refresh with scripts/update-npm-tool.sh gh-axi
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "gh-axi";
  version = "0.1.58";
  entryPoint = "dist/bin/gh-axi.js";
  hash = "sha256-h1u9M/z7GU7bGRCrFbJv81PYlI7h9Kxk8jiq6tl9Cko=";
  depsHash = "sha256-dbH4LP1HATnMIrFopD/VafrRMQkBmrc0Rbyj8EG91Mc=";
  description = "GitHub operations across issues, pull requests, workflows and releases";
  homepage = "https://github.com/kunchenguid/gh-axi";
}
