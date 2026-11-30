# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Version agreement across the sources that pin it, added once Meson and
the metainfo gave the project a third and fourth place to forget a bump
in (chantier 5)."""

import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

from bougeotte.ui.constants import APP_VERSION

REPO = Path(__file__).parent.parent


def _pyproject_version() -> str:
    data = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def _meson_version() -> str:
    text = (REPO / "meson.build").read_text(encoding="utf-8")
    match = re.search(r"\bversion:\s*'([^']*)'", text)
    assert match, "no version field in meson.build"
    return match.group(1)


def _metainfo_latest_release() -> str:
    tree = ET.parse(REPO / "data" / "io.github.vertours.Bougeotte.metainfo.xml")
    release = tree.find("./releases/release")
    assert release is not None, "no <release> in the metainfo"
    version = release.get("version")
    assert version, "the latest <release> has no version attribute"
    return version


def test_version_sources_agree() -> None:
    sources = {
        "bougeotte.ui.constants.APP_VERSION": APP_VERSION,
        "pyproject.toml": _pyproject_version(),
        "meson.build": _meson_version(),
        "metainfo latest release": _metainfo_latest_release(),
    }
    assert len(set(sources.values())) == 1, sources
