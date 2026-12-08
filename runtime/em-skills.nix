{ emSkills, lib, ... }:

let
  targetRoots = [
    ".agents/skills"
    ".claude/skills"
    ".codex/skills"
    ".config/opencode/skills"
  ];
  skillsRoot = "${emSkills}/skills";
  entries = builtins.readDir skillsRoot;
  skillNames = builtins.filter (
    name: entries.${name} == "directory" && builtins.pathExists "${skillsRoot}/${name}/SKILL.md"
  ) (builtins.attrNames entries);
in
{
  home.file =
    if skillNames == [ ] then
      throw "em-skills: no skill directories containing SKILL.md found in ${skillsRoot}"
    else
      lib.listToAttrs (
        lib.concatMap (
          root:
          map (name: {
            name = "${root}/${name}";
            value.source = "${skillsRoot}/${name}";
          }) skillNames
        ) targetRoots
      );
}
