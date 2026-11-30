# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

project(
  'bougeotte',
  version: '1.0.0',
  license: 'GPL-3.0-or-later',
  meson_version: '>= 1.9',
)

python = import('python')

# The launcher targets whichever interpreter carries PyGObject. Under the
# GNOME runtime and in CI that is plain `python3`; on a host with a split
# between the tooling venv and the system interpreter, point it at the one
# that can `import gi` with `-Dpython=/usr/bin/python3`.
py = python.find_installation(get_option('python'))

prefix = get_option('prefix')
bindir = prefix / get_option('bindir')
datadir = prefix / get_option('datadir')
pkgdatadir = datadir / meson.project_name()

subdir('src')
subdir('data')
subdir('po')

# `meson test` runs the pytest suite. pytest is a development dependency
# and is resolved from PATH, so run this from the activated project venv
# (`pip install --group dev`, see CONTRIBUTING.md).
pytest = find_program('pytest', required: false)
if pytest.found()
  test(
    'pytest',
    pytest,
    args: ['-q'],
    workdir: meson.project_source_root(),
    timeout: 120,
  )
else
  message('pytest not found, the "pytest" test is skipped')
endif

# No gnome.post_install(): Bougeotte ships as a Flatpak only (no traditional
# FHS-prefix package), and icon/desktop-database indexing for a sandboxed
# app is handled by Flatpak's own export mechanism, not by this hook.
