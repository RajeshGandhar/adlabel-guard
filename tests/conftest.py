import pytest

from adlabel import media
from adlabel.store import Store
from evals import creatives
from evals.common import DETAILS


@pytest.fixture(scope="session")
def details():
    return dict(DETAILS)


@pytest.fixture(scope="session")
def creative():
    """A 336 x 280 development creative as PNG bytes."""
    return media.encode(creatives.make(7, 7007, (336, 280)), "image/png")


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "store")
