import api


def test_api_imports_from_repo_root() -> None:
    assert api.__name__ == "api"
