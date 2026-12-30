import pytest

from posr import pipeline


@pytest.fixture(scope="session")
def out():
    """Run the whole pipeline once, in memory, without touching results/."""
    return pipeline.build(write=False)
