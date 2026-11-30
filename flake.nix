# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs
{
  description = "Bougeotte : suivi du vélo elliptique de bureau";

  # Dernière version stable de NixOS au moment de l'écriture (26.05 "Yarara"),
  # vérifiée sur https://nixos.org/blog/announcements/ et non d'après la
  # mémoire du modèle. Gardé au chantier 6a (retrait d'installer.sh) : ce
  # fichier ne sert plus qu'au développement (devShell), jamais à
  # l'installation, que le Flatpak remplace désormais entièrement.
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs = { self, nixpkgs }:
    let
      systemes = [ "x86_64-linux" "aarch64-linux" ];
      pourChaqueSysteme = f: nixpkgs.lib.genAttrs systemes (systeme: f systeme);
    in {
      devShells = pourChaqueSysteme (systeme:
        let
          pkgs = import nixpkgs { system = systeme; };
          python = pkgs.python3.withPackages (p: [ p.pygobject3 ]);
        in {
          default = pkgs.mkShell {
            # gettext : compile po/fr.po en .mo, soit à la main (avant le
            # chantier 5), soit via `meson compile` (chantier 5 et après).
            # meson/ninja : build système du chantier 5 (manifeste Flatpak,
            # metainfo, desktop, lancement du paquet installé).
            packages = [
              python
              pkgs.gtk4
              pkgs.libadwaita
              pkgs.gobject-introspection
              pkgs.gettext
              pkgs.meson
              pkgs.ninja
            ];
          };
        });
    };
}
