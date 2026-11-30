#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Lance Bougeotte sans installation : python3 bougeotte.py

Le code vit dans src/bougeotte/ (donnees, calculs, ui) ; ce script ne fait
qu'ajouter src/ au chemin d'import et démarrer l'application.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from bougeotte.ui import main

if __name__ == "__main__":
    sys.exit(main())
