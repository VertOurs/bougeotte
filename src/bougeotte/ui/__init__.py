# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""GTK4 / libadwaita interface: window, pages, timer, dialogs.

Composite widgets (window, pages, history rows) are loaded from .ui
files (see templates.py); behaviour is split by topic: app.py (window,
system integration, entry point), session_page.py, progress_page.py,
dialogs.py. Bougeotte (app.py) combines them as mixins into one class
that still shares a single instance's state.
"""

from .app import Bougeotte, main

__all__ = ["Bougeotte", "main"]
