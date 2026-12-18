from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import APP_NAME, CORS_ORIGINS, FRONTEND_DIST
from .database import Base, SessionLocal, engine
from .models import User
from .routers import academics, admin, attendance, auth, imports, insights, people, reports
from .services import ml_service


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if not db.query(User).first():
            from database.seed import seed
            seed(db)
        ml_service.ensure_model(db)
    yield


app = FastAPI(title=APP_NAME, version="2.0.0", lifespan=lifespan,
              description="REST API for the TREKVERSE Smart Campus Management & Student Intelligence System.")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])

for r in (auth, people, academics, attendance, insights, reports, imports, admin):
    app.include_router(r.router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin"})
    return resp


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    return JSONResponse({"detail": "Unexpected server error. Please try again or contact the administrator."}, status_code=500)


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok"}


if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        f = (FRONTEND_DIST / path).resolve()
        if path and FRONTEND_DIST.resolve() in f.parents and f.is_file():
            return FileResponse(f)
        return FileResponse(FRONTEND_DIST / "index.html")
