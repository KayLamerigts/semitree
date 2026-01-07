"""FastAPI application for semitree UI."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from semitree.ui.backend import services
from semitree.ui.backend.routes import couples, sources, jobs

# Default sources path (can be overridden via SEMITREE_SOURCES_PATH env var)
DEFAULT_SOURCES_PATH = Path(__file__).parents[4] / "datav2" / "sources"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize graph on startup."""
    sources_path = Path(os.environ.get("SEMITREE_SOURCES_PATH", str(DEFAULT_SOURCES_PATH)))
    services.init_graph(sources_path)
    yield


app = FastAPI(
  title="Semitree API",
  description="Semi-automated family tree source verification",
  version="0.1.0",
  lifespan=lifespan,
)

# CORS for local development (React runs on different port)
app.add_middleware(
  CORSMiddleware,
  allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

# Include routers
app.include_router(couples.router, prefix="/api/couples", tags=["couples"])
app.include_router(sources.router, prefix="/api/sources", tags=["sources"])
app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])


@app.get("/api/health")
def health_check():
  """Health check endpoint."""
  return {"status": "ok"}


# In production, serve React build from static files
# frontend_path = Path(__file__).parent.parent / "frontend" / "dist"
# if frontend_path.exists():
#     app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend")
