"""Write docs/openapi.json for the frontend client: `uv run python -m api.export_openapi`."""

import json
from pathlib import Path

from api.app import create_app
from api.services import make_services
from intvia.providers import Providers
from intvia.providers.fakes import FakeSTT, FakeTTS, ScriptedLLM

OUT = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"


def spec() -> str:
    svc = make_services(lambda sink: Providers(ScriptedLLM(), FakeSTT(), FakeTTS()), salt="x")
    return json.dumps(create_app(svc, run_cleanup_task=False).openapi(), indent=2) + "\n"


if __name__ == "__main__":
    OUT.write_text(spec(), encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
