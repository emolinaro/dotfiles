{
  description = "fixture flake for the update-release tests";

  inputs = {
    # Comments and follows lines must not confuse the input scanner.
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-26.05-darwin";
    branchy-input.url = "github:fixture-owner/happy-repo/main";
    refless-input.url = "github:fixture-owner/happy-repo";
    pathy-input.url = "path:./skills";
    side-input = {
      url = "github:fixture-owner/side-repo/v1.0.0";
      flake = false;
    };
    gone-input.url = "github:fixture-owner/gone-repo/v1.0.0";
    skills-input = {
      # Block form, like the real em-skills input.
      url = "github:fixture-owner/happy-repo/v2.0.0";
      flake = false;
    };
    shorthand-input.url = "github:fixture-owner/happy-repo/v2.0.0";
    nix-darwin = {
      url = "github:nix-darwin/nix-darwin/nix-darwin-26.05";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    inputs@{ self, ... }:
    {
      # Decoy outside the inputs block: a whole-file scan would report
      # homeConfigurations and trap as flake inputs.
      homeConfigurations = {
        trap.url = "github:fixture-owner/decoy-repo/v0.0.0";
      };
    };
}
