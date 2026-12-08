import pytest

from model.train import train


@pytest.fixture(scope="session")
def model_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("m") / "model.pkl"
    train(str(path))
    return str(path)