# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

# The package ships as application data under <datadir>/bougeotte/bougeotte,
# and the launcher puts that directory on sys.path. This keeps the install
# working under any prefix, without depending on the interpreter's
# site-packages.
install_subdir(
  'bougeotte',
  install_dir: pkgdatadir,
  exclude_directories: ['__pycache__', 'core/__pycache__', 'ui/__pycache__'],
)

configure_file(
  input: 'bougeotte.in',
  output: 'bougeotte',
  configuration: {
    'PYTHON': py.full_path(),
    'PKGDATADIR': pkgdatadir,
  },
  install: true,
  install_dir: bindir,
  install_mode: 'rwxr-xr-x',
)
