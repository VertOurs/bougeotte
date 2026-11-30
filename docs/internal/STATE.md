# État courant

STATE.md décrit l'état courant, pas l'historique : `git log` et les pull
requests portent le détail. Le plan est dans `ROADMAP.md`, les décisions
dans `CLAUDE.md`.

## Avancement

Chantiers 1 à 4c terminés et fusionnés dans `main` (versions `0.1.0` à
`0.4.0`, tags annotés) : outillage et documentation, extraction de
`core/` (types stricts, aucun import `gi`), correctifs de robustesse,
format de données v3, réécriture de l'interface en `Gtk.Template`,
passage à `gettext`, puis finitions du chantier 4c (vrais types dans
`core/`, derniers identifiants français traduits, `record_session()`
déplacé dans `core/`, `ui/__init__.py` découpé en paquet, deux bugs
réels corrigés sur la reprise de séance après un crash). Détail complet
dans `git log` et les PR fusionnées.

Chantiers 5 (Flatpak) et 6a (documentation) terminés par la mission
autonome n° 5 (30/11/2026) : PR #7 (`build/chantier-5-flatpak` vers
`main`) et PR #8 (`docs/chantier-6a-docs`, empilée) fusionnées en squash
par la mission autonome n° 6, tag `v0.5.0`.

**Chantier 7 (publication) terminé**, mission autonome n° 6
(30/11/2026) : ce dépôt (`VertOurs/bougeotte`) est la publication,
historique neuf, version `1.0.0`
([release](https://github.com/VertOurs/bougeotte/releases/tag/v1.0.0),
`bougeotte.flatpak` attaché). Voir la section correspondante
ci-dessous et `ROADMAP.md`.

## Prérequis du chantier 5 (Flatpak)

Vérifiés en lecture seule le 30/11/2026 (mission autonome n° 5), tous verts :

1. `flatpak remotes --user` : dépôt `flathub` déjà présent.
2. `flatpak list --user --runtime` : `org.gnome.Platform//51` et
   `org.gnome.Sdk//51` déjà installés. Version 51 reconfirmée comme runtime
   stable courant sur `flathub.org/apps/org.gnome.Platform` ce même jour.
3. `flatpak-builder` n'est pas installé en système et ne doit pas l'être
   (décision figée de la mission 5). Il s'utilise en ponctuel :
   ```
   nix shell nixpkgs#flatpak-builder.out -c flatpak-builder ...
   ```
   Vérifié fonctionnel (`flatpak-builder-1.4.4`) le 30/11/2026.
4. `~/.var/app/io.github.vertours.Bougeotte` n'existait pas avant cette
   mission (vérifié par un simple test d'existence, sans rien y lire).
   Installé et testé pendant la mission (constructions successives,
   captures d'écran pour `metainfo.xml`), puis désinstallé en fin de
   mission (`flatpak uninstall --user -y --delete-data`) pour revenir à
   l'état constaté en phase 0 : ton premier vrai lancement affichera bien
   l'écran d'import, pas les données de test.

Autorisations utilisées au chantier 5 : écrire le manifeste Flatpak et
`metainfo.xml`/`.desktop` dans le dépôt ; `flatpak-builder --user --install`
et `flatpak run` en mode utilisateur pour Bougeotte seul ; aucun accès
réseau au-delà du dépôt Flathub déjà configuré.

## Branches existantes

- `refactor/chantier-4c-core-types` et `feat/chantier-4c-ui-split` :
  fusionnées dans `main` via PR GitHub (squash, commit `a6181e0`).
  Conservées, pas supprimées, comme `feat/chantier-4a-ui-rewrite`
  avant elles.
- `origin/public-propre` : un commit unique et propre (`9fd7e72`,
  26/11/2026), e-mail noreply GitHub déjà utilisé, données personnelles
  déjà sorties. Pas d'autre action pour l'instant ; son sort se décide au
  chantier 7, avec la section « Avant toute publication » de `ROADMAP.md`.

## Plateforme

- GNOME 51 confirmé comme runtime stable courant sur Flathub (vérifié de
  nouveau le 28/11/2026, pas de mémoire) : toujours la version à utiliser
  au chantier 5.
- SHA des actions GitHub épinglées dans `.github/workflows/ci.yml`,
  vérifiés via `gh api` le 26/11/2026 : `actions/checkout` v7.0.1 →
  `3d3c42e5aac5ba805825da76410c181273ba90b1` ; `actions/setup-python`
  v7.1.0 → `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`.
- Vérifiés via `gh api` et l'API du registre `ghcr.io` le 30/11/2026, pour
  le job CI du chantier 5 : `flatpak/flatpak-github-actions/flatpak-builder`
  v6.8 (30/08/2026) → `aa777012a985fe1b1fd3e66ea2173609cf0c9a70` ; image de
  conteneur `ghcr.io/flathub-infra/flatpak-github-actions:gnome-51` →
  digest `sha256:c9ef2bd7f2458a5c9066ad991017f3b7545f8ba6cffdac262f0785f952ff682f`.
  Dépôt `flathub-infra/flatpak-github-actions` archivé depuis, remplacé par
  le fork maintenu `flatpak/flatpak-github-actions` (même nom d'image
  ghcr.io, construite depuis `flathub-infra/actions-images`).

## Chantier 5 : plan des commits (phase 1)

Écrit avant exécution (mission autonome n° 5, 30/11/2026). Un commit par
étape verte, pour qu'un arrêt laisse toujours un état cohérent :

1. `docs(state)` : ce point d'étape (prérequis revérifiés, plan).
2. `build` : Meson et Ninja dans `flake.nix` (devShell), squelette
   `meson.build`/`meson.options`/`src/meson.build`/`po/meson.build`,
   retrait du `.mo` commité (généré par Meson désormais, voir décision
   ci-dessous), mise à jour de `CLAUDE.md` et du test de traduction périmé.
3. `build(data)` : `.desktop`, `metainfo.xml`, icône symbolique. Prévu en
   `.desktop.in`/`metainfo.xml.in` au départ ; finalement des fichiers
   statiques, voir décision 4 ci-dessous. Captures d'écran prises sur le
   Flatpak construit (`data/screenshots/today.png` et `progress.png`,
   onglets Aujourd'hui avec des données d'exemple inventées et Progrès au
   premier lancement avec la bannière d'import) : leurs URL dans
   `metainfo.xml` (`raw.githubusercontent.com/VertOurs/bougeotte/main/...`)
   ne résoudront qu'une fois le dépôt public (chantier 7), pas avant.
   Même chose pour les badges CI et licence ajoutés à `README.md` au
   chantier 6a (`github.com/VertOurs/bougeotte/actions/...`).
4. `build(flatpak)` : manifeste `io.github.vertours.Bougeotte.yml`.
5. `feat(ui)` : écran vide + bouton « Importer mes données » au premier
   lancement sans fichier de données, logique testée dans `core/`.
6. `ci` : job `meson` (setup/compile/test) et job `flatpak` (lint +
   build) sur push et pull request.
7. `docs` : `CHANGELOG.md` et `STATE.md`, incrément de version recommandé.

Écart par rapport à ce plan noté ici si besoin, en cours de route.

**Écart constaté** : les étapes 4 (manifeste) et 5 (import au premier
lancement) ont fini dans le même commit (erreur de `git add` lors du
`reset` partiel, remarquée après coup). Message du commit corrigé pour
décrire les deux, pas de nouvelle tentative de les séparer (pas encore
poussé, mais pas de valeur à perdre du temps dessus).

Autre point relevé pendant la construction : un run `pytest --cov` complet
pouvait sembler bloqué (plus de 90 s, alors que la suite tourne en ~1 s) à
cause des dossiers de construction Flatpak laissés dans l'arbre de travail
(`.flatpak-builder/`, `build-flatpak/`, `build/`) : la découverte de tests
de pytest les traverse par défaut (aucun `testpaths` dans `pyproject.toml`),
et l'arborescence OSTree du runtime GNOME, pleine de liens symboliques, la
ralentit fortement. Pas un bug du code ; `rm -rf .flatpak-builder
build-flatpak build` avant de lancer les tests en local (tous les trois
sont dans `.gitignore`, jamais commités, donc sans effet en CI).

## Décisions prises seul (à relire)

1. **Le `.mo` compilé n'est plus commité.** `po/meson.build` le régénère à
   la construction avec `i18n.gettext()`, en lui passant `install_dir:
   pkgdatadir / 'bougeotte' / 'locale'` (le module ajoute lui-même
   `<langue>/LC_MESSAGES/`) : `core/data.py` cherche le catalogue à un
   chemin relatif à son propre module, pas un `LOCALEDIR` standard, mais
   `install_dir` suffit à l'y installer sans rien changer au code
   d'exécution. Le test `tests/test_translations.py`, qui vérifiait la
   fraîcheur du fichier commité, n'a plus d'objet et est retiré ; `*.mo`
   passe dans `.gitignore`. Alternative écartée (et d'abord choisie par
   erreur avant d'être corrigée après une relecture sous-agent) : un
   `custom_target` appelant `msgfmt` à la main, en pensant à tort que
   `i18n.gettext()` ne permettait pas de choisir le dossier d'installation.
2. **Pas de `gresource` pour les fichiers `.ui`.** `templates.py` continue
   de les charger par chemin de fichier relatif au module
   (`Gtk.Template(filename=...)`) ; Meson les installe simplement à côté
   des modules Python (`install_subdir`), sans les compresser en
   ressource binaire. Alternative écartée : suivre Rature qui bundle un
   `.gresource`, plus proche de l'usage GNOME classique mais un
   changement d'architecture non demandé par ce chantier (règle 3 de
   `CLAUDE.md`).
3. **Pas de `gnome.post_install()`.** Les hooks de cache d'icônes et de
   base de données desktop ne servent qu'à une installation FHS
   traditionnelle (paquet natif) ; Bougeotte n'en a aucune (Flatpak
   seul), et le Flatpak gère lui-même l'intégration des icônes/`.desktop`
   via son mécanisme d'export. Alternative écartée : le garder par
   habitude (copié de Rature, qui en a besoin pour AUR/COPR) : fait aussi
   échouer `meson setup` en local si `update-desktop-database` n'est pas
   sur la machine (constaté), pour un hook qui ne sert à rien ici.
4. **`.desktop` et `metainfo.xml` restent des fichiers statiques, pas de
   `.in` ni `i18n.merge_file()`.** Les traduire n'est demandé ni par
   `CLAUDE.md` ni par cette mission (le chantier 4b portait sur l'appli
   elle-même, pas ses métadonnées de bureau) ; alternative écartée, notée
   pour un chantier futur si souhaité.
5. **Bundle `.flatpak` dans `dist/`, non commité.** Dossier choisi pour
   rester facile à distinguer de `build`/`build-flatpak` (sorties de
   construction intermédiaires) ; `*.flatpak` dans `.gitignore` couvre
   déjà n'importe quel chemin, donc `dist/` n'a pas besoin d'une entrée
   séparée.
6. **Exception de lint `appid-url-not-reachable`
   (`build-aux/flatpak/lint-exceptions.json`).** CI (PR #7, 1ʳᵉ tentative)
   rouge : `flatpak-builder-lint manifest` vérifie que l'identifiant
   inversé (`io.github.vertours.Bougeotte`) résout vers une page GitHub
   accessible, ce qui est impossible tant que le dépôt reste privé
   (`CLAUDE.md` règle 12). Cette règle est de toute façon pensée pour une
   soumission Flathub, jamais prévue ici (règle 4). Exclue via
   `--exceptions --user-exceptions`, le mécanisme prévu par l'outil lui-même
   (pas de contournement artisanal, cohérent avec `repo-lint-exceptions.json`
   chez Rature), à retirer au chantier 7 une fois le dépôt public.

## Chantier 6a : plan des commits (phase 2)

Écrit avant exécution (mission autonome n° 5, 30/11/2026), sur
`docs/chantier-6a-docs` empilée sur `build/chantier-5-flatpak` (PR #7,
CI verte). Un commit par étape verte :

1. `docs(state)` : ce point d'étape.
2. `docs` : `README.md` en anglais avec captures (celles du chantier 5,
   `data/screenshots/`), à la place de `LISEZMOI.md`.
3. `docs` : `docs/ARCHITECTURE.md`.
4. `docs` : ADR (`docs/adr/`), au minimum Flatpak seul, séparation
   `core/`/`ui`, format des données v3.
5. `docs` : `SECURITY.md`.
6. `build` : retrait d'`installer.sh` (le Flatpak le remplace). Vérifié
   en l'écrivant : `flake.nix` ne contenait en réalité qu'un `devShell`,
   jamais de sortie d'installation séparée ; la « partie installation »
   visée par le plan initial de `ROADMAP.md` était `installer.sh`
   lui-même (il copiait `flake.nix`/`flake.lock` pour son enrobage NixOS
   à l'exécution). Rien à retirer du fichier, donc, au-delà de son
   commentaire d'en-tête annonçant ce retrait ; le `devShell` reste,
   encore utile au développement et à la barrière de qualité (`CLAUDE.md`
   et `ROADMAP.md` à jour sur ce point).
7. `docs` : chantier 6b (tests d'interface `gtk4-broadwayd`) déplacé
   dans le backlog de `ROADMAP.md`, après la publication.
8. Relecture de tous les fichiers `.md` modifiés (commandes, chemins,
   affirmations vérifiés contre le dépôt actuel) ; corrections dans les
   commits concernés plutôt qu'un commit séparé si trouvé avant de
   pousser.

Écart par rapport à ce plan noté ici si besoin, en cours de route.

## Bundle `.flatpak` (pour le chantier 7)

Construit localement pour ce chantier, jamais commité, jamais attaché à
une release (hors cadre de la mission 5) :

```
nix shell nixpkgs#flatpak-builder.out nixpkgs#appstream -c \
  flatpak-builder --force-clean --repo=repo build-flatpak \
  build-aux/flatpak/io.github.vertours.Bougeotte.yml
nix shell nixpkgs#flatpak -c \
  flatpak build-bundle repo dist/bougeotte.flatpak \
  io.github.vertours.Bougeotte master
```

Au chantier 7 (publication), l'attacher à chaque release GitHub
(`gh release upload`), probablement depuis un futur workflow `release.yml`
déclenché par un tag `vX.Y.Z` (voir celui de Rature pour un exemple, en
retirant tout ce qui concerne le dépôt auto-hébergé et la signature GPG,
hors périmètre tant que la décision Flathub/auto-hébergement du chantier 7
n'est pas prise).

## Chantier 7 : publication (mission autonome n° 6, 30/11/2026)

Branche `chore/chantier-7-prepare` depuis `main`, phase 2 (préparation,
dans le dépôt actuel) de la mission. Plan des commits, écrit avant
exécution, un commit par étape verte :

1. `docs(state)` : ce point d'étape et ce plan.
2. `docs(internal)` : correction du constat d'audit de confidentialité
   (voir ci-dessous).
3. `build` : version `1.0.0` partout (`pyproject.toml`, `meson.build`,
   `src/bougeotte/ui/constants.py`, nouvelle entrée `<release>` dans
   `metainfo.xml`, `CHANGELOG.md`).
4. `docs(readme)` : section Status « Finished and maintained », section
   Installing depuis le bundle de la release.
5. `ci` : `release.yml`, sur le modèle de celui de Rature (lu en lecture
   seule), sans GPG ni GitHub Pages ni job AUR (aucun des deux hors
   périmètre de ce chantier et de Bougeotte).
6. `docs(claude)` : règle 12 remplacée par les règles d'un dépôt public ;
   section 1 mise en cohérence.

Écart par rapport à ce plan noté ici si besoin, en cours de route.

**Écart constaté** : relecture sous-agent (recruteur technique exigeant,
voir « Barrière de qualité ») après le commit 6, trois constats fondés
corrigés dans un commit `fix` ajouté à la suite plutôt que dans les
commits d'origine (pas encore poussés, pas de valeur à perdre à les
garder séparés pour la trace) :
- `CLAUDE.md` affirmait « le dépôt est public depuis le chantier 7 »,
  un fait pas encore vrai au moment où cette branche fusionne dans le
  dépôt actuel (la republication avec historique neuf est la phase 3,
  distincte). Reformulé en « à partir du chantier 7 », qui reste vrai
  à tout moment de la transition plutôt que de trancher un instant T.
- `.github/workflows/release.yml` : l'action `flatpak-builder` était
  épinglée sur le SHA de l'objet *tag annoté* `v6.8`
  (`aa777012a985fe1b1fd3e66ea2173609cf0c9a70`), pas sur le commit qu'il
  désigne. Corrigé vers le vrai SHA de commit
  (`79327416609af08178ad73b352877e51450790b3`, celui que Rature utilise
  pour la même action) ; le même défaut préexistait dans `ci.yml`
  (chantier 5, copié tel quel ici), corrigé au même endroit par
  cohérence, hors périmètre strict de ce chantier mais trivial et sûr.
- `release.yml` : la clé de cache (`cache-key: ...${{ github.sha }}`)
  ne correspond pas au commit réellement construit lors d'une
  republication manuelle (`workflow_dispatch`), où `github.sha` est la
  pointe de la branche par défaut, pas le tag republié. Remplacée par
  `${{ env.RELEASE_TAG }}`.

### Audit de confidentialité (phase 2, dépôt actuel)

Recherché dans l'arbre suivi (`git grep`) sous toutes les formes listées
par la mission (poids et date de première séance retirés le 26/11/2026,
e-mails, chemins `/home/`, noms de machine, prénoms, commune/adresse,
jetons/clés, fichiers de données réelles, dossiers de construction),
plus une relecture visuelle des deux captures d'écran et de leurs chunks
PNG (`tEXt`) pour une métadonnée personnelle.

- **Trouvé, corrigé** : le titre de `docs/internal/REVUE_CODE.md`
  reprenait la date réelle de la première séance (retirée du code le
  26/11/2026) dans son intitulé (« Revue de code initiale (JJ mois AAAA) »).
  Date retirée du titre ; aucune autre occurrence dans le dépôt (vérifié
  par une seconde recherche après correction).
- **Faux positif, sans valeur à relever** : une recherche brute du poids
  retiré du code (sans unité) remonte deux correspondances à l'intérieur
  des octets compressés des deux captures PNG ; aucune des deux images ne
  l'affiche visuellement, et leurs chunks `tEXt` ne contiennent que des
  coordonnées de fenêtre et son titre (« Bougeotte »), rien de personnel.
- Fichiers `tests/data/formats/*/example.json` : vérifiés, valeurs
  toutes inventées (déjà le cas avant cette mission), nom de fichier
  distinct du motif `data*.json` recherché.
- Rien trouvé : e-mails hors `vertours.dev@gmail.com`/noreply GitHub,
  chemins `/home/`, noms de machine, prénoms, commune/adresse, jetons ou
  clés, fichier de données réel, dossier de construction commité. Cette
  recherche de prénoms a été rejouée après coup sur l'arbre final de la
  branche (donc après l'ajout, dans `CLAUDE.md`, du nom complet associé
  au pseudonyme VertOurs) : toujours rien, et ce nom n'entrait de toute
  façon pas dans son périmètre, étant une identité déjà publique
  explicitement autorisée par cette mission (comme pour Rature), pas une
  donnée à protéger.

### Décisions prises seul (à relire), suite

7. **Redaction de la date dans `REVUE_CODE.md` : suppression pure plutôt
   que remplacement par une formulation vague.** Inventer une date
   relative (« à l'automne 2026 ») aurait pu laisser croire à une autre
   date réelle ; le titre se passe très bien de date, le fichier n'étant
   référencé nulle part par une date. Alternative écartée : dater le
   document de son ajout au dépôt Git plutôt que de l'événement qu'il
   décrit, jugé trompeur.

### Phases 3 et 4 : republication et passage en public

`VertOurs/bougeotte` (phase 3) : historique neuf, un seul commit
(`Bougeotte 1.0.0`), identité `Raphaël Perrin
<78792355+VertOurs@users.noreply.github.com>` vérifiée (auteur et
committer). Second audit de confidentialité sur ce dossier avant le
premier push : mêmes recherches qu'en phase 2, rien trouvé. CI verte
(5 jobs) dès le premier push. L'ancien dépôt est devenu
`VertOurs/bougeotte-dev`, privé, `origin` du dossier de travail habituel
repointé vers lui avant toute autre opération.

Phase 4 : dépôt passé en public (`gh repo edit --visibility public`),
réglages alignés sur Rature (fusion squash uniquement, suppression
automatique des branches fusionnées, wiki activé, pas de secret
requis). La branche `chore/finish-publication` retire l'exception de
lint devenue sans objet et coche la liste « Avant toute publication »
de `ROADMAP.md`. Tag annoté `v1.0.0` sur `main`, workflow `release.yml`
déclenché par ce tag réussi du premier coup : la
[release](https://github.com/VertOurs/bougeotte/releases/tag/v1.0.0)
porte `bougeotte.flatpak`. Vérifié sans session authentifiée
(`curl -I`) : la page du dépôt, les deux captures d'écran du
`metainfo.xml` et la page de la release répondent toutes `200`.

### Phase 5 : rangement

`VertOurs/bougeotte-dev` archivé (`gh repo archive`), jamais supprimé,
toujours privé. Dossier `bougeotte-public`, clone neuf de
`VertOurs/bougeotte` à côté du dossier de travail habituel, identité
noreply réglée, `.claude/settings.local.json` copié : `ruff`, `mypy`
(avec et sans PyGObject), `pytest --cov` (100 %), `meson setup/compile/
test` et la construction du Flatpak (sans l'installer) y passent tous,
preuve que le dépôt public se construit seul depuis un clone propre.
