# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Bougeotte : suivi ludique du vélo elliptique de bureau (GTK4 + libadwaita).

Quatre modules :
- `core.data`         : chargement, sauvegarde, validation et migration (aucune
                         dépendance GTK)
- `core.calculations` : logique pure (kcal, programme, badges, rappels) (aucune
                         dépendance GTK)
- `core.timer`        : minuteur de séance pur, horloge injectable (aucune
                         dépendance GTK)
- `ui`                 : fenêtre et widgets GTK4 / libadwaita

Les trois premiers sont réexportés ici pour un accès direct (`bougeotte.kcal(...)`),
pratique pour les tests comme pour une utilisation en script.
"""

from .core.calculations import *  # noqa: F403
from .core.data import *  # noqa: F403
from .core.timer import *  # noqa: F403
from .ui import Bougeotte, main  # noqa: F401
