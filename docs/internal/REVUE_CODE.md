# Revue de code initiale

Périmètre : `pedale.py` (809 lignes), `installer.sh`, `LISEZMOI.md`, `pedale.svg`.

Méthode : lecture complète, `ruff`, `bash -n`, `xmllint`, puis exécution de la logique avec des fichiers de données abîmés. L'interface GTK n'a pas pu être lancée pendant la revue. Les points marqués « lecture » viennent du code, pas d'une exécution.

## Verdict

- Pour un outil personnel : propre et lisible.
- Sécurité : risque faible (appli locale, pas de réseau, pas de sous-processus, pas d'`eval`).
- Pour un projet durable : il manque des tests, une licence, un packaging propre et la validation du fichier de données.

## À conserver

- Écriture du JSON en deux temps (fichier temporaire puis `os.replace`)
- Annulation et rétablissement d'une séance
- Module importable sans GTK (la logique se teste sans interface)
- Aucune dépendance externe
- Récupération d'un fichier JSON syntaxiquement invalide ou vide (copie `data-illisible-<horodatage>.json`)
- Estimation des kcal avec la formule standard (MET × 3,5 × poids / 200 × minutes), présentée comme estimation

## Tester la logique sans GTK

`charger()` et `sauver()` lisent `DATA_DIR` et `DATA_FILE` au moment de l'appel : les réassigner suffit pour rediriger vers un dossier temporaire.

```python
import importlib.util

spec = importlib.util.spec_from_file_location("app", "pedale.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
app.DATA_DIR = tmp_path          # dossier temporaire
app.DATA_FILE = tmp_path / "data.json"
```

## Bugs

| # | Gravité | Vérifié | Problème | Comment reproduire | Attendu |
|---|---|---|---|---|---|
| 1 | Haute | exécution | `charger()` ne rattrape que le JSON syntaxiquement cassé. Un JSON valide mais inattendu fait planter l'appli au démarrage, sans message (lancée depuis le menu : `Terminal=false`). | Écrire dans `data.json` : `[]`, `null` ou `{"seances": null}` (`AttributeError` dans `charger()`) ; une date invalide `"date": "pas une date"` (`ValueError`) ; une séance sans `type` (`KeyError`) ; `"poids": "abc"` (`TypeError`). Les trois derniers plantent au démarrage de l'interface (`message_du_jour`, `stats`, `kcal`). | Valider le contenu, mettre le fichier de côté (comme pour le JSON cassé), prévenir par un toast et repartir avec des données vides. |
| 2 | Haute | exécution | `sauver()` n'est pas protégé. Une erreur d'écriture (disque plein, dossier en lecture seule) lève une exception dans un rappel GTK : la séance reste en mémoire, se perd à la fermeture, sans alerte. | Rediriger `DATA_DIR` vers un chemin dont le parent est un fichier : `NotADirectoryError`, non rattrapée par `enregistrer()`, `poids_change()`, `annuler_derniere()`, `retablir()`, `verifier_badges()`. | Rattraper `OSError`, afficher un toast d'erreur, ne rien perdre en silence. |
| 3 | Moyenne | exécution | « Annuler la dernière » ne retire pas le badge débloqué. Il reste sans séance et ne se redéclenche jamais. | Enregistrer une séance (badge « Premier coup de pédale »), puis annuler. `data["badges"]` contient toujours `premiere`. | Recalculer les badges depuis les stats au lieu de les stocker. |
| 4 | Moyenne | exécution | Le poids est appliqué à tout l'historique : `kcal()` utilise le poids courant pour toutes les séances. Modifier le poids dans l'onglet Progrès change les totaux passés et peut changer les badges liés aux kcal. | Calculer `kcal()` pour une même séance avec deux poids différents. | Historique des pesées ; kcal calculées avec la pesée connue à la date de la séance. |
| 5 | Moyenne | lecture | Rien ne se rafraîchit à minuit si l'appli reste ouverte. Le lendemain, « Séance du jour faite » et « cette semaine » sont faux. | Laisser l'appli ouverte d'un jour à l'autre. | Rafraîchir avec un minuteur léger ou quand la fenêtre reprend le focus. |
| 6 | Basse | lecture | Un double clic sur « J'ai pédalé sans le minuteur » enregistre deux séances (aucune confirmation ni garde). | Double clic rapide. | Désactiver le bouton brièvement ou confirmer. |
| 7 | Basse | à tester | Le son de fin peut être muet : `Gtk.MediaFile` ne lève pas d'erreur sans lecteur audio, donc le repli `Display.beep()` ne se déclenche pas. Risque plus fort via `nix-shell` (GStreamer absent ?). | Terminer une séance sur NixOS. | Repli fiable, ou compter sur le son de la notification. |
| 8 | Basse | lecture | `saisie_manuelle()` classe la séance en `complete` dès que la durée atteint l'objectif : un pédalage tranquille long fait avancer la grille du programme. | Saisir 20 min manuellement alors que l'objectif est de 15 min. | Ne pas faire avancer la grille (voir « pédalage libre » dans le backlog). |

## Autres remarques mineures (lecture)

- Le fichier est remplacé sans `fsync` : une coupure de courant peut laisser un fichier vide.
- Les dates sont enregistrées sans fuseau horaire (heure locale) : les jours peuvent se décaler en voyage.
- Une séance en cours n'est écrite qu'à la fin : un plantage la perd.
- Fermer la fenêtre avant 1 minute de séance abandonne la séance sans message.
- « Annuler » dans le toast ne fait rien (sans message) si une séance est en cours.
- Un seul emplacement pour « Rétablir » : deux annulations de suite perdent la première.
- `poids_change()` réécrit le fichier et reconstruit l'onglet à chaque pas du sélecteur.
- Seules les 10 dernières séances sont visibles.
- Symboles `✓` et `▶` et couleurs sans texte alternatif (accessibilité).

## Sécurité

| Gravité | Constat | Action |
|---|---|---|
| Basse | `data.json` est créé en `0644` (mesuré) et contient le poids. | Dossier en `0700`, fichier en `0600`. |
| Basse | `installer.sh` insère `$HOME` sans guillemets dans le script NixOS (`--run "python3 $LIB/pedale.py"`) et dans `Exec=` du `.desktop`. Un chemin avec espace casse le lancement. | Ajouter les guillemets nécessaires. |
| Basse | `nix-shell -p` n'est pas épinglé (version de nixpkgs du moment), évalué à chaque lancement, et échoue si `NIX_PATH` ne contient pas nixpkgs (configurations en flakes). | `flake.nix` ou Flatpak. |
| Basse | Trois `except Exception` muets (inhibition, son, notification). | Journaliser avec `logging`. |
| Info | L'appli tourne sans sandbox (accès à tout `$HOME`). | Flatpak. |
| Info | L'échappement HTML des toasts est correct. Les alertes `ruff` S311 (`random`) sont des faux positifs. | Rien. |

## Maintenabilité

- Compatibilité : libadwaita ≥ 1.4 est requis (`Adw.ToolbarView` et `Adw.SpinRow` datent de la 1.4). `gi.require_version("Adw", "1")` accepte aussi une version plus ancienne : sur une distribution plus ancienne, l'appli plante avec une trace invisible. À vérifier au démarrage avec `Adw.MINOR_VERSION` et un message clair.
- Le champ `"version": 1` du JSON n'est jamais relu : aucune migration possible aujourd'hui.
- Pas de tests, de licence, de CI ni de journaux.
- Un seul fichier de 809 lignes (classe d'interface d'environ 500 lignes) : correct à cette taille.
- `ruff` (règles E, F, W, B, S, UP, SIM, C90, N, PL, ligne à 100) : 27 remarques sans gravité (12 valeurs « magiques », 10 lignes trop longues, 2 faux positifs `random`, 2 `try/except/pass`, 1 simplification).
- Documentation : `LISEZMOI.md` ne couvre que Fedora et NixOS, et ne donne pas de version minimale. Le message d'erreur de `main()` renvoie à « NixOS : voir LISEZMOI.md », qui n'explique pas le lancement manuel.
- Données personnelles codées en dur : le poids par défaut (`POIDS_DEFAUT`) et une première séance injectée par `donnees_initiales()`. Sans importance pour un usage privé, bloquant avant toute publication (voir `docs/internal/ROADMAP.md`).
