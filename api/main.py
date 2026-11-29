"""Production entry point: `uvicorn api.main:app` (TDD §12). Wiring comes from env vars."""

from api import logs
from api.app import create_app
from api.services import services_from_env
from intvia.config.loader import Settings

settings = Settings()
logs.setup(settings.log_level)
app = create_app(services_from_env(settings))
