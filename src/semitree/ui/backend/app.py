import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from semitree.ui.backend import services
from semitree.ui.backend.routes import couples, sources

DEFAULT_SOURCES_PATH = Path(__file__).parents[4] / "data_semitree" / "sources"


@asynccontextmanager
async def lifespan(app: FastAPI):
    sources_path = Path(os.environ.get("SEMITREE_SOURCES_PATH", str(DEFAULT_SOURCES_PATH)))
    services.init_service(sources_path)
    yield


app = FastAPI(
  title="Semitree API",
  description="Semi-automated family tree source verification",
  version="0.1.0",
  lifespan=lifespan,
)

app.add_middleware(
  CORSMiddleware,
  allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

app.include_router(couples.router, prefix="/api/couples", tags=["couples"])
app.include_router(sources.router, prefix="/api/sources", tags=["sources"])


@app.get("/api/health")
def health_check():
  return {"status": "ok"}
