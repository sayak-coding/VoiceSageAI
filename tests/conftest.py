import os

import pytest

from voicesageai.generator.config import GeneratorConfig
from voicesageai.generator.simulate import Simulation

# The transformer is the default engine; the suite uses TF-IDF so it never downloads a model. Tests that exercise the
# transformer path set the variable themselves.
os.environ["VOICESAGE_NLP_MODEL"] = "tfidf"


@pytest.fixture(scope="session")
def ds_small():
    """Clean small-scale world, simulated once for the whole test session."""
    return Simulation(GeneratorConfig(scale="small", seed=11)).run()
