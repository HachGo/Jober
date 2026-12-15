from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from jobget.api import auth, me
from jobget.core.config import get_settings
from jobget.core.errors import ApiError, api_error_handler


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="job_get API", version="0.1.0")
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_middleware(
        CORSMiddleware, allow_origins=s.allowed_origins, allow_methods=["*"], allow_headers=["*"]
    )

    v1 = APIRouter(prefix="/v1")
    v1.include_router(auth.router)
    v1.include_router(me.router)
    app.include_router(v1)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
