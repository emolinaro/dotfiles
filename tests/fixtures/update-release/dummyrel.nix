{
  fetchurl,
  lib,
  stdenvNoCC,
}:

let
  version = "1.0.0";
  releases = {
    aarch64-darwin = {
      os = "darwin";
      arch = "arm64";
      hash = "sha256-OLDHASH-DARWIN-ARM64";
    };
    x86_64-darwin = {
      os = "darwin";
      arch = "amd64";
      hash = "sha256-OLDHASH-DARWIN-AMD64";
    };
    aarch64-linux = {
      os = "linux";
      arch = "arm64";
      hash = "sha256-OLDHASH-LINUX-ARM64";
    };
    x86_64-linux = {
      os = "linux";
      arch = "amd64";
      hash = "sha256-OLDHASH-LINUX-AMD64";
    };
  };
  release =
    releases.${stdenvNoCC.hostPlatform.system}
      or (throw "dummyrel is unsupported on ${stdenvNoCC.hostPlatform.system}");
in
stdenvNoCC.mkDerivation {
  pname = "dummyrel";
  inherit version;

  src = fetchurl {
    url = "https://github.com/fixture-owner/fixture-repo/releases/download/v${version}/dummyrel-v${version}-${release.os}-${release.arch}.tar.gz";
    inherit (release) hash;
  };

  sourceRoot = ".";
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    install -Dm755 dummyrel "$out/bin/dummyrel"
    runHook postInstall
  '';

  meta = {
    description = "Fixture release package for the update-release tests";
    homepage = "https://github.com/fixture-owner/fixture-repo";
    license = lib.licenses.mit;
    mainProgram = "dummyrel";
    platforms = builtins.attrNames releases;
  };
}
