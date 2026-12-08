{ emSkills, pkgs }:

let
  filesFor =
    source:
    (import ../runtime/em-skills.nix {
      emSkills = source;
      inherit (pkgs) lib;
    }).home.file;
  fixtureFiles = filesFor (toString ./fixtures/em-skills/populated);
  emptyResult = builtins.tryEval (filesFor (toString ./fixtures/em-skills/empty));
  releaseFiles = filesFor emSkills;
in
assert
  builtins.attrNames fixtureFiles == [
    ".agents/skills/example"
    ".claude/skills/example"
    ".codex/skills/example"
    ".config/opencode/skills/example"
  ];
assert builtins.all (
  file: file.source == "${toString ./fixtures/em-skills/populated}/skills/example"
) (builtins.attrValues fixtureFiles);
assert !emptyResult.success;
assert builtins.length (builtins.attrNames releaseFiles) > 0;
pkgs.runCommand "em-skills-test" { } ''
  touch "$out"
''
