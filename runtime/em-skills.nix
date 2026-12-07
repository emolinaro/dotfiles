{ emSkills, lib, ... }:

let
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
        map (name: {
          name = ".agents/skills/${name}";
          value.source = "${skillsRoot}/${name}";
        }) skillNames
      );
}
