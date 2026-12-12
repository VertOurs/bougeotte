# CLAUDE.md

Document de cadrage à l'usage de Claude. Lu automatiquement en mode agent.

À lire au début de chaque session, dans cet ordre :

1. ce fichier
2. `docs/internal/ROADMAP.md`, le chantier en cours
3. `docs/internal/STATE.md`, l'état courant

---

## 1. Le projet

Application de bureau GNOME nommée **Bougeotte** (ex-Pédale), qui suit
l'usage personnel d'un vélo elliptique de bureau par son auteur : un
programme de 4 semaines, plus du pédalage libre sans objectif. Voir
`CONTRIBUTING.md` (section Scope) pour ce qui est volontairement hors
périmètre.

L'auteur s'appelle VertOurs.

**Second objectif, explicite : amener ce dépôt au niveau de qualité du
projet Rature de VertOurs, pour qu'il puisse être montré à un recruteur
technique exigeant et lui plaire.** Cela vaut pour le code, l'historique
git, les messages de commit, les tests, la CI et la lisibilité de
l'ensemble. Impressionner ici veut dire rigueur et sobriété (code simple,
lisible, typé, testé, décisions documentées), pas abstraction gratuite ni
sur-ingénierie. Solutions simples, stables et maintenables plutôt
qu'élégantes et complexes. À partir du chantier 7
(`docs/internal/ROADMAP.md`), `VertOurs/bougeotte` devient le dépôt
**public** du projet, sous ce même nom, avec un historique neuf :
l'ancien dépôt privé devient alors `VertOurs/bougeotte-dev`, archivé,
jamais supprimé.

---

## 2. Décisions figées

Discutées et tranchées en phase 0 de la refonte (26/11/2026). **Ne pas les
rouvrir** sans demande explicite.

| Sujet | Choix |
|---|---|
| Nom | Bougeotte (ex-Pédale) |
| Identifiant | `io.github.vertours.Bougeotte` |
| Compte GitHub | VertOurs |
| Adresse e-mail des commits | `vertours.dev@gmail.com`, la même que pour Rature, jamais une autre |
| Distribution | Flatpak uniquement, jamais Flathub (même raisonnement que l'ADR 0001 de Rature : Flathub interdit le contenu assisté par IA) |
| Langue du code, des commentaires, des commits et des titres de PR | Anglais, comme Rature (voir `CONTRIBUTING.md`). Transition terminée au chantier 4c : plus aucun identifiant français dans `core/` ni `ui/`, y compris les valeurs du paramètre `mode` (`"program"`/`"gentle"`/`"free"`), qui sont bien sérialisées dans le marqueur de séance |
| Langue de `CLAUDE.md`, `ROADMAP.md`, `STATE.md` | Français, sans tiret cadratin |
| Langue de `CONTRIBUTING.md` | Anglais (document public) |
| Traductions | `gettext`, dossier `po/`, chaînes sources anglaises, traduction française complète dans `po/fr.po` (texte actuel copié tel quel), chantier 4b |
| Système de build | Meson, à partir du chantier 5 |
| Licence | GPL-3.0-or-later |
| Runtime | GNOME courant, jamais une version en fin de vie, vérifié sur la documentation Flathub au moment du chantier |
| Architecture | `core/` sans aucun import `gi`, séparé de `ui/`, à partir du chantier 2 |
| Interface | Fichiers `.ui` + `Gtk.Template`, modèles de liste, à partir du chantier 4a |
| Données | JSON versionné (v3 actuel), écriture atomique avec `fsync`, migrations testées, sauvegarde avant toute migration |
| Qualité | `ruff` (règles de Rature, plus `C90`), `mypy` strict sur `core/` (bloquant en CI à partir du chantier 2), `pytest` + `pytest-cov` (100 % de couverture de branches visé sur les modules sans `gi`) |
| Jalons | Sens des incréments de version : `docs/internal/ROADMAP.md` |

---

## 3. Démarrage, données et tests

- Lancer sans installer : `python3 bougeotte.py` (GTK4 et libadwaita ≥ 1.4
  requis ; sous NixOS, `nix develop -c python3 bougeotte.py`). Installer
  pour l'utilisateur courant, depuis le chantier 5 : construire le
  Flatpak et l'installer (`README.md`, section « Flatpak »).
  `installer.sh` (installation hors Flatpak) a été retiré au
  chantier 6a, le Flatpak le remplaçant.
- Données réelles de l'utilisateur : `~/.local/share/bougeotte/data.json`
  (format version 3). À partir du chantier 5 (Flatpak), elles vivront dans
  `~/.var/app/io.github.vertours.Bougeotte/data/bougeotte/` ; voir le
  mécanisme de migration prévu dans `docs/internal/ROADMAP.md`.
- **Ne jamais lire, écrire ni déplacer ces fichiers réels sans accord
  explicite.** Tout lancement manuel de test isole les dossiers de données
  et d'état, pour ne jamais déclencher une migration sur le vrai fichier :

  ```
  XDG_DATA_HOME=/tmp/bougeotte-test/data \
  XDG_STATE_HOME=/tmp/bougeotte-test/state \
  python3 bougeotte.py
  ```

  Sous NixOS, avec l'environnement de développement du dépôt
  (`flake.nix`, section 2) plutôt que des paquets système :

  ```
  nix develop -c env \
  XDG_DATA_HOME=/tmp/bougeotte-test/data \
  XDG_STATE_HOME=/tmp/bougeotte-test/state \
  python3 bougeotte.py
  ```

  Chaque checklist de contrôle visuel donnée à l'utilisateur doit inclure
  l'une de ces deux commandes (ou son équivalent), tant que le Flatpak
  n'existe pas.
- Chaînes traduisibles depuis le chantier 4b : `po/fr.po` (source anglaise,
  traduction française) se compile en `src/bougeotte/locale/fr/LC_MESSAGES/
  bougeotte.mo`, le fichier binaire que `gettext` charge réellement
  (chemin relatif au module `core/data.py`, pas un `LOCALEDIR` standard).
  Depuis le chantier 5 (Meson), ce `.mo` n'est plus commité : `meson
  compile` le régénère à chaque fois depuis `po/fr.po` (`po/meson.build`).
  Pour lancer l'appli en mode développement (`python3 bougeotte.py`,
  sans Meson) avec les traductions à jour, le compiler à la main :

  ```
  nix develop -c msgfmt -o src/bougeotte/locale/fr/LC_MESSAGES/bougeotte.mo po/fr.po
  ```
- `core/` s'importe sans GTK : la logique (calculs, minuteur, chargement,
  sauvegarde) se teste sans interface.
- Suite de tests dans `tests/` (`pytest`). La fixture `isolated_app` (dans
  `tests/conftest.py`) redirige `DATA_DIR`, `DATA_FILE`, `STATE_DIR` et
  `SESSION_FILE` vers un dossier temporaire : à utiliser pour tout test
  touchant `load()`, `save()` ou une migration.
- Les tests n'utilisent que des valeurs inventées, jamais une donnée réelle.

---

## 4. Règles absolues

1. **Ne jamais perdre ni casser `data.json`.** Tout changement de format
   est une nouvelle version, avec migration testée et sauvegarde du fichier
   avant que la migration ne s'exécute.
2. **`core/` n'importera jamais `gi`, GTK, Adw ni Gdk**, dès qu'il existera
   (chantier 2). Aucune exception.
3. **Un chantier à la fois.** Ne pas proposer une fonctionnalité d'un
   chantier ultérieur, même facile. La noter dans `docs/internal/ROADMAP.md`
   et passer à autre chose.
4. **Ni Flathub.** Écarté définitivement (voir la décision ci-dessus). Ne
   pas reproposer.
5. **Pas de nouvelle dépendance sans validation explicite.** Trois
   catégories, à ne pas confondre :
   - Exécution : runtime GNOME (PyGObject, GTK, libadwaita) et bibliothèque
     standard Python. Rien d'autre.
   - Construction : `gettext` (`msgfmt`, dans le flake), depuis le
     chantier 4b, pour compiler `po/fr.po` à la main ; Meson à partir du
     chantier 5, qui automatisera cette compilation.
   - Développement : `ruff`, `mypy`, `pytest`, `pytest-cov`.
6. **Les migrations de données sont testées avant d'être livrées.** Il
   existe des données réelles dès aujourd'hui : toujours les sauvegarder
   avant un test de migration qui les toucherait, et ne jamais lancer de
   test directement sur le vrai fichier (voir section 3).
7. **Dépendances toujours à jour.** Runtime GNOME, version de Python,
   actions de CI : toujours une version courante et supportée. Vérifier sur
   la documentation (Flathub pour le runtime) avant d'écrire ou de mettre à
   jour un manifeste ou une CI. Ne jamais se fier à sa mémoire.
8. **Les idées qui surgissent en cours de route vont dans
   `docs/internal/ROADMAP.md`**, jamais dans la session en cours.
9. **Rappeler le versionnage.** À chaque fusion susceptible de donner lieu
   à une version, signaler quel incrément s'applique et pourquoi.
10. **Aucun renvoi vers un fichier qui n'existe pas**, même entre deux
    commits d'une même pull request.
11. **Contredire quand c'est nécessaire.** Une mauvaise idée doit être
    signalée et argumentée ; la décision revient ensuite à l'utilisateur.
12. **Dépôt public à partir du chantier 7.** `VertOurs/bougeotte` devient
    alors le dépôt public du projet, avec un historique neuf : l'ancien
    dépôt, qui contenait des données personnelles codées en dur dans ses
    premiers commits, devient `VertOurs/bougeotte-dev`, privé et archivé,
    jamais supprimé. Conséquences, dès que ce dépôt est public :
    - Travail toujours par branche et pull request ; jamais de push direct
      sur `main`.
    - Aucune donnée personnelle (poids, date réelle, chemin `/home/...`,
      nom de machine, e-mail autre que `vertours.dev@gmail.com` ou
      l'adresse noreply ci-dessous) dans le code, un commit, une PR ou la
      documentation.
    - Identité des commits destinés à ce dépôt : `Raphaël Perrin
      <78792355+VertOurs@users.noreply.github.com>`, la même que Rature.
    - Jamais de `git push --force`, jamais de réécriture d'une branche
      déjà poussée.

---

## 5. Travail en mode agent

1. **Jamais de travail sur `main`.** Une branche par tâche, toujours.
2. **Jamais de `git commit` ni de `git push` sans validation explicite.**
   Présenter le plan complet des commits, un message par commit, avant d'en
   écrire un seul. Un accord unique sur ce plan vaut pour tous les commits
   qu'il liste. Toute intention absente du plan demande une nouvelle
   validation. Le `git push` reste soumis à un accord distinct.
3. **Une modification à la fois.** Pas de refactoring massif non demandé,
   même s'il paraît évident. Le proposer, ne pas le faire.
4. **Lire avant d'écrire.** Consulter l'état réel des fichiers plutôt que
   de supposer.
5. **Ne jamais toucher aux données réelles de l'utilisateur** sans demande
   explicite (voir section 3).
6. **Tenir `docs/internal/STATE.md` à jour** en fin de session.

---

## 6. Ce que Claude peut vérifier, et ce qu'il ne peut pas

À dire honnêtement plutôt qu'à laisser croire.

**Vérifiable en mode agent** : syntaxe, `ruff`, `mypy`, `pytest`, lancement
de l'application (avec les données isolées, section 3) et lecture des
erreurs en sortie. À partir du chantier 5 : `meson compile`, `meson test`,
construction du Flatpak.

**Non vérifiable, jamais** : le rendu visuel. Alignements, lisibilité,
comportement au redimensionnement, cohérence avec les recommandations
d'interface GNOME. Après toute modification de `ui/` ou des fichiers
`.ui`, fournir une checklist de contrôle visuel à l'utilisateur, avec la
commande de lancement isolée de la section 3.

---

## 7. Manière de travailler attendue

- Étapes courtes, numérotées, concrètes, en français, sans tiret cadratin
  (parenthèses à la place).
- Checklists plutôt que paragraphes ; peu de théorie, des commandes
  exécutables.
- L'utilisateur a une énergie variable : découper en blocs qui tiennent en
  une session courte (une heure au plus), finir une étape proprement avant
  d'en commencer une autre.
- Toujours terminer par une action unique et immédiatement faisable.
- Une mauvaise idée se signale et s'argumente ; la décision revient ensuite
  à l'utilisateur.

---

## 8. Conventions du dépôt

Les conventions du dépôt (style de code, messages de commit, branches,
fusion, versionnage, commandes de vérification) vivent dans
`CONTRIBUTING.md`. Elles s'appliquent aussi à l'agent.

---

## 9. Ce qui a déjà posé problème

- **Lancement de test sans isoler les données.** Un lancement manuel sans
  `XDG_DATA_HOME`/`XDG_STATE_HOME` a déclenché une vraie migration sur le
  fichier réel de l'utilisateur. Toujours isoler (section 3), sans
  exception, même pour un essai rapide.
- **Option `ruff` mal placée.** `allowed-confusables` vit directement sous
  `[tool.ruff.lint]`, pas sous un sous-tableau `[tool.ruff.lint.ruff]` qui
  n'existe pas. Vérifier avec `ruff rule <code>` plutôt que de deviner.
- **Champ `authors` oublié.** Absent du premier commit de configuration de
  `pyproject.toml`, ajouté après coup dans un commit séparé. Vérifier le
  fichier complet après une décision qui le concerne, pas seulement la
  partie qu'on vient d'écrire.

---

## 10. Définition de « terminé »

**À la charge de Claude**

- [ ] `core/` n'importe jamais `gi` (dès qu'il existe, test qui le vérifie)
- [ ] Chaînes visibles marquées traduisibles, `po/fr.po` complet (à partir
  du chantier 4b)
- [ ] Tests couvrant le comportement ajouté ou corrigé ; 100 % de couverture
  de branches sur les modules sans `gi` (à partir du chantier 2)
- [ ] `ruff check`, `ruff format --check`, `pytest --cov` passent ; `mypy`
  aussi à partir du chantier 2
- [ ] Le Flatpak se construit encore (à partir du chantier 5)
- [ ] `CHANGELOG.md` mis à jour
- [ ] `docs/internal/STATE.md` mis à jour
- [ ] Incrément de version annoncé et justifié

**À la charge de VertOurs**

- [ ] Contrôle visuel de toute modification d'interface
- [ ] Validation du message de commit
- [ ] Fusion de la pull request, CI verte

---

## 11. État courant

Voir `docs/internal/STATE.md`, mis à jour en fin de chaque session.

## État central (Tour de contrôle)

L'état de ce dépôt est suivi dans le dépôt GitHub privé VertOurs/etats-projets,
fichier `claude/etat-bougeotte.md`. Règles : le `CLAUDE.md` de ce dépôt-là.

À la fin de chaque grosse séance, et quand je dis « synchro » :
1. Si VertOurs/etats-projets est accessible, ou peut être ajouté à la session
   avec accès en écriture : mets l'état à jour selon ses règles, puis committe
   sur son `main` avec le message `etat(bougeotte): synchro du AAAA-MM-JJ`.
   Ce commit ne touche que etats-projets, jamais ce dépôt-ci.
2. Sinon : donne-moi le fichier complet dans un bloc de code.

Pour le détail, renvoie au `docs/internal/STATE.md` de ce dépôt s'il existe,
sans le recopier.
