# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

app_id = 'io.github.vertours.Bougeotte'

install_data(
  app_id + '.desktop',
  install_dir: datadir / 'applications',
)

desktop_validate = find_program('desktop-file-validate', required: false)
if desktop_validate.found()
  test(
    'desktop-file-validate',
    desktop_validate,
    args: [meson.current_source_dir() / app_id + '.desktop'],
  )
endif

install_data(
  app_id + '.metainfo.xml',
  install_dir: datadir / 'metainfo',
)

appstreamcli = find_program('appstreamcli', required: false)
if appstreamcli.found()
  test(
    'appstreamcli-validate',
    appstreamcli,
    args: ['validate', '--no-net', meson.current_source_dir() / app_id + '.metainfo.xml'],
  )
endif

install_data(
  'icons/hicolor/scalable/apps' / app_id + '.svg',
  install_dir: datadir / 'icons/hicolor/scalable/apps',
)

install_data(
  'icons/hicolor/symbolic/apps' / app_id + '-symbolic.svg',
  install_dir: datadir / 'icons/hicolor/symbolic/apps',
)
