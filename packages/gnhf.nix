# Pinned npm artifact; refresh with scripts/update-npm-tool.sh gnhf
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "gnhf";
  version = "0.1.54";
  entryPoint = "dist/cli.mjs";
  hash = "sha256-8Q4B2hQ46gfhkIpSUsRS9vTjbZh1JP0th6u9VY3Gqew=";
  depsHash = "sha256-uCgn5AnRvOexB6nJdOdFlBjSN9PrWmdm75py/76M1pw=";
  description = "Give coding agents a verification loop they must satisfy";
  homepage = "https://github.com/kunchenguid/gnhf";
}
