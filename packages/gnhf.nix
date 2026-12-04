# Pinned npm artifact; refresh with scripts/update-npm-tool.sh gnhf
{ callPackage, lib }:
callPackage ./npm-tool.nix {
  pname = "gnhf";
  version = "0.1.53";
  entryPoint = "dist/cli.mjs";
  hash = "sha256-gKTVLBd8lRKnl/swfQGyEdyyUQ+2JVV/OGsHo81RDoA=";
  depsHash = "sha256-9N350bEyqMxAxvQLnp2nStjxLPwebL58aaI7N2w4siI=";
  description = "Give coding agents a verification loop they must satisfy";
  homepage = "https://github.com/kunchenguid/gnhf";
}
