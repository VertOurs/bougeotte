# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

# core/data.py looks up the catalogue relative to its own module
# (src/bougeotte/locale/), not a standard LOCALEDIR, so install_dir points
# there instead of the module's own default (datadir/locale).
i18n = import('i18n')
i18n.gettext(
  'bougeotte',
  languages: ['fr'],
  install_dir: pkgdatadir / 'bougeotte' / 'locale',
)
