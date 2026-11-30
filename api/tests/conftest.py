from collections.abc import Iterator

import pytest

from api.tests.api_helpers import Api, make_api


@pytest.fixture
def api() -> Iterator[Api]:
    yield from make_api()
