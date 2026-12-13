"""Shared test fixtures."""
import pytest

from spend.storage import connect


@pytest.fixture
def conn():
    """A fresh, empty database in RAM for each test."""
    c = connect(":memory:")
    yield c          # the test runs here
    c.close()        # cleanup after the test
