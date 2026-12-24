# Development environment for NixOS: `nix-shell`, or direnv with .envrc.
# Nix gives Python, Inkscape and the font; the Python packages come from pip (requirements.txt) into .venv.
{ pkgs ? import <nixpkgs> { } }:

pkgs.mkShell {
  packages = [
    pkgs.python312
    pkgs.inkscape # PDFs and close-ups of the maps
  ];

  # Libraries that prebuilt pip wheels expect from the system.
  LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath [
    pkgs.stdenv.cc.cc.lib
    pkgs.zlib
  ];

  # The maps name the font Ubuntu Sans; without it Inkscape silently takes another one.
  # Every city has the same font file.
  FONTCONFIG_FILE = pkgs.makeFontsConf {
    fontDirectories = [ ./cities/wien/assets/fonts ];
  };
}
