from importlib.metadata import version

import research


def test_package_is_installed() -> None:
    assert research.__doc__
    assert version("research-assistant")
