# Feuille de route Bougeotte

Appli GNOME de suivi du vélo elliptique de bureau, pour un usage personnel.

Contexte d'usage : l'utilisateur dépasse le programme prévu, car il aime être
en mouvement. Il fait 15 min plus intensives, puis pédale tranquillement en
plus.

Les étapes 0 à 3 (renommage, robustesse des données, pédalage libre et format
v2, suivi du poids et export) sont terminées ; leur détail reste dans
l'historique git. Ce document décrit maintenant les chantiers suivants,
amorcés le 26/11/2026 pour amener le projet au niveau de qualité de Rature.

**L'avancement réel vit dans `docs/internal/STATE.md`.** Les listes
ci-dessous décrivent le périmètre de chaque chantier, pas son état (sauf la
section « Avant toute publication », dont les cases suivent l'avancement
réel, comme avant ce document).

## Chantier 1 : outillage et documentation

- PR `build/tooling` : licence GPL-3.0-or-later, `ruff`/`mypy`/`pytest`/
  `pytest-cov`, CI renforcée (jobs séparés, actions épinglées par SHA),
  plancher Python relevé à 3.13.
- PR `docs/project-guidelines` (ce fichier en fait partie) : `CHANGELOG.md`,
  déplacement de `REVUE_CODE.md` et de cette feuille de route vers
  `docs/internal/`, `STATE.md`, `CONTRIBUTING.md`, réécriture de `CLAUDE.md`.

## Chantier 2 : extraction de `core/` et correctifs

- **2a** : extraction complète de la logique métier vers
  `src/bougeotte/core/`, écrite directement en anglais (voir
  `CONTRIBUTING.md`). Pas seulement `donnees.py` et `calculs.py` : toute la
  logique aujourd'hui dans `ui.py` migre aussi (type de séance, minuteur
  avec pause, phases et fin automatique, reprise après un plantage,
  détection de fin de semaine, import et export, nouveaux badges, kcal en
  cours). Le minuteur devient un modèle pur, avec une horloge injectable
  pour le tester sans attendre. Annotations de types complètes, `mypy`
  strict bloquant en CI à partir de ce chantier, 100 % de couverture de
  branches. Comportement strictement identique à aujourd'hui ; tests qui
  figent ce comportement avant tout changement.
  - Reste signalé (relecture sous-agent, mission n° 2, 27/11/2026),
    **corrigé au chantier 4c** : le marqueur de session persisté
    (`write_session_marker`/`read_session_marker`, `core/data.py`) gardait
    des clés françaises (`mode`, `duree`, `debut_horloge`, `cumul`,
    `en_pause`, `objectif_minutes`, `niveau`).
  - Reste signalé (mission n° 2, chantier 4b, 27/11/2026), **corrigé au
    chantier 4c** : certaines clés de dictionnaires internes, jamais
    sérialisées, restaient en français (`todays_session()` : `titre`,
    `semaine`, `numero`, `niveau`, `fourchette`, `entretien` ; `stats()` :
    `completes`, `douces`, `cette_semaine`, `semaines_pleines` ;
    `weight_trend()` : `poids`).
- **2b** : correctifs qui ne touchent pas au format des données, un test en
  échec écrit avant chaque correctif (détails et façon de reproduire :
  `docs/internal/REVUE_CODE.md`) :
  - séance fantôme enregistrée après une fermeture de moins d'une minute, et
    horodatage de relance utilisé à la place du vrai début ; à confirmer
    avec l'utilisateur avant de l'enregistrer.
  - la règle « un niveau plus bas » cassée par une séance non intense après
    une séance courte.
  - fausse pesée injectée au premier lancement.
  - refus des dates futures (logique, dans `core/` ; le champ de saisie
    concerné disparaît au chantier 4).

## Chantier 3 : robustesse de la sauvegarde et format v3

- `fsync` manquant dans `sauver()`.
- Refus explicite d'un fichier à une version de données future, au lieu de
  l'accepter silencieusement.
- Format v3, dans la même migration puisqu'il y en a une de toute façon :
  identifiants stables pour les séances et les pesées (évite les collisions
  quand deux entrées partagent la même date), et clés du JSON traduites en
  anglais.
- Migrations testées sur des fichiers d'exemple par version
  (`tests/data/formats/v1`, `v2`, `v3`), avec sauvegarde du fichier avant
  que la migration ne s'exécute.
- Fichier illisible : détection et copie de secours fiables (l'affichage par
  `Adw.Banner`, lui, attend l'interface du chantier 4).

## Chantier 4 : réécriture de l'interface

- **4a** : interfaces `.ui` chargées par `Gtk.Template`, modèles de liste
  (`Gio.ListStore`) à la place de la reconstruction complète de l'historique
  à chaque changement. Comportement identique à aujourd'hui.
  - `Adw.Banner` à la place du toast de 4 secondes pour le fichier illisible.
  - le champ de saisie du chemin d'import disparaît, remplacé par
    `Gtk.FileDialog`.
  - molette de souris sur le champ de poids pendant un défilement, et
    popovers jamais détachés : à corriger avec la nouvelle interface plutôt
    que deux fois.
  - raccourcis clavier (démarrer, mettre en pause, terminer, quitter).
  - fenêtre « À propos » (`Adw.AboutDialog`).
  - retrait de l'override `ignore_errors` sur `bougeotte.ui` dans
    `pyproject.toml` (`[[tool.mypy.overrides]]`) : accepté en mission n° 2
    à la condition que `ui.py` ait des annotations de type une fois réécrit
    avec `Gtk.Template`, ce qui rend l'override inutile.
- **4b** : anglais dans le code, `gettext`, catalogue `po/fr.po` complet (le
  texte français actuel y est copié tel quel, sans retraduction).
- **4c** : finitions, à la suite d'une relecture externe de `main` (v0.3.0)
  qui a trouvé des points bloquants pour montrer ce dépôt à un recruteur
  technique exigeant. Dernier chantier à toucher le code avant le Flatpak et
  la publication.
  - De vrais types dans `core/` : `TypedDict` pour les données enregistrées
    (phase, séance, pesée, fichier complet, marqueur de séance), `dataclass
    (frozen=True)` pour les résultats calculés (séance du jour, statistiques,
    point de tendance du poids, badges). Plus aucun `cast` ni `Any` dans
    `core/`, sauf à la frontière JSON (le résultat brut de `json.loads`,
    avant validation).
  - Plus aucun nom français dans le code : clés de la séance du jour,
    des statistiques, identifiants de badges, clé `poids` de la courbe,
    classe CSS `carte` (et les autres classes CSS du même type : `minuteur`,
    `case`/`faite`/`actuelle`, `stat-valeur`, `verrouille`), clés du
    marqueur de séance.
  - `record_session()` (construction de la séance, détection de fin de
    semaine ou de programme, nouveaux badges) sort de l'interface et vit
    dans `core/`, avec des tests.
  - Override `[[tool.mypy.overrides]]` sur `gi`/`gi.*`
    (`ignore_missing_imports = true`) à la place des `# type: ignore
    [import-not-found]` inline, qui ne couvrent pas l'erreur obtenue
    quand PyGObject est réellement installé (`import-untyped`).
  - Test qui vérifie que le `.mo` commité correspond à `po/fr.po` ;
    `.mypy_cache/` dans `.gitignore`.
  - Bug corrigé : une séance interrompue proposée par un toast de 4
    secondes se perdait si la réponse n'arrivait pas à temps (le marqueur
    était effacé avant la réponse). Remplacé par une vraie boîte de
    dialogue (`Adw.AlertDialog`), marqueur effacé seulement après une
    réponse explicite.
  - `ui/__init__.py` (1 314 lignes) découpé en modules lisibles.
    Retrait des 5 `noqa` restants et de leurs commentaires « chantier 4 »
    périmés.
  - `docs/internal/STATE.md` réduit à l'état courant (l'historique détaillé
    des missions précédentes reste dans `git log` et les PR fusionnées).

### Backlog (trouvé en cours de route, pas dans ce chantier)

- Test de complétude des traductions : vérifier que chaque chaîne `_()`
  du code a bien une entrée dans `po/fr.po`. Trouvé manquant au
  chantier 4c (deux nouvelles chaînes de boîte de dialogue restées sans
  traduction jusqu'à ce qu'une vérification manuelle les repère) ; le
  test qui existait alors (vérifier que le `.mo` commité correspondait
  au `.po`) a disparu avec le `.mo` commité lui-même au chantier 5
  (Meson le compile désormais à la construction), donc ce backlog reste
  entier.
- Test qui scanne statiquement `core/` à la recherche d'un import `gi`
  (Rature en a un). Aujourd'hui, cette garantie repose sur le job CI
  `test-python`, qui n'installe pas PyGObject : un import accidentel
  ferait tout échouer, mais sans message explicite. Relevé en écrivant
  `docs/adr/0002-core-ui-separation.md` au chantier 6a.

## Chantier 5 : Flatpak

- Manifeste Flatpak, runtime GNOME courant (version vérifiée sur la
  documentation Flathub au moment du chantier, jamais de mémoire), build
  Meson.
- Fichier `metainfo.xml` avec captures d'écran, fichier `.desktop`, icône
  symbolique, et bundle `.flatpak` attaché à chaque release GitHub.
- Migration des données : export depuis l'ancienne version (fichier visible
  dans le dossier personnel), puis bouton « Importer mes données » au
  premier lancement du Flatpak si aucune donnée n'est trouvée dans le bac à
  sable. Portail de fichiers, sans `--filesystem`.
- Vérifier la taille du curseur dans le Flatpak : sous `nix develop`, le
  curseur de la souris apparaît anormalement grand dans la fenêtre de
  l'application (constaté en mission n° 2, 27/11/2026). Cause probable :
  thème/taille de curseur absent du shell Nix de développement, pas un bug
  de l'application (`ui.py` ne touche jamais au curseur). À confirmer une
  fois le Flatpak construit, qui a son propre environnement graphique.

## Chantier 6a : documentation

- `README.md` en anglais avec captures d'écran, à la place de
  `LISEZMOI.md`.
- `ARCHITECTURE.md` et ADR (au minimum : Flatpak seul, séparation
  `core/`/`ui`, format des données).
- `SECURITY.md`.
- Retrait d'`installer.sh`, remplacé par le Flatpak du chantier 5.
  `flake.nix`/`flake.lock` restent (voir `docs/internal/STATE.md`,
  « Décisions prises seul ») : ils ne servaient à l'installation que par
  ce script, et continuent de fournir le `devShell` de développement et
  de la barrière de qualité.

## Chantier 7 : publication

Terminé (mission autonome n° 6, 30/11/2026) : dépôt public, historique
neuf, tag et release `v1.0.0` (`bougeotte.flatpak` attaché). Voir
`docs/internal/STATE.md` pour le détail.

- `origin/public-propre` : instantané obsolète d'avant la refonte,
  resté dans l'ancien dépôt (`VertOurs/bougeotte-dev`), désormais
  privé et archivé. Aucune action : ce dépôt n'est plus celui qui
  avance.
- Section « Avant toute publication » ci-dessous : faite.
- `appid-url-not-reachable` retiré de
  `build-aux/flatpak/lint-exceptions.json`, l'URL de l'identifiant
  d'application étant désormais accessible (dépôt public).

## Backlog (après la publication)

- **Tests d'intégration de l'interface** : de vrais widgets sous
  `gtk4-broadwayd`, dans le SDK GNOME installé par le Flatpak du
  chantier 5 (même principe que le job `ui` de Rature). Anciennement
  chantier 6b ; déplacé ici au chantier 6a pour ne garder, avant
  publication, que les chantiers qui y mènent directement.

## Avant toute publication (dépôt public)

Fait (mission autonome n° 6, 30/11/2026) : `https://github.com/VertOurs/bougeotte`
est maintenant le dépôt public du projet, avec un historique neuf (un seul
commit, `Bougeotte 1.0.0`). L'ancien dépôt, qui contenait l'historique
détaillé avec les données personnelles codées en dur de ses tout premiers
commits, est devenu `VertOurs/bougeotte-dev`, privé et archivé.

- [x] Sortir les données personnelles codées en dur (poids par défaut générique, plus de première séance pré-remplie)
- [x] Ne pas garder l'historique actuel pour la version publique : il contient ces données. Republié avec un historique neuf (un seul commit propre), dans un nouveau dépôt.
- [x] Utiliser l'adresse e-mail « noreply » du fournisseur (GitHub) pour les commits publics
- [x] Vérifier qu'aucun fichier de données (`data*.json`) ni aucune pesée n'est dans le dépôt
