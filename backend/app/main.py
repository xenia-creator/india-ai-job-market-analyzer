"""FastAPI application entry point."""

from fastapi import FastAPI

from backend.app.api import health, mining, olap, pipeline, resume, stats
from backend.app.core.logging import setup_logging

setup_logging()

app = FastAPI(title="AI/ML Job Market Analyzer (India)")
app.include_router(health.router)
app.include_router(olap.router)
app.include_router(mining.router)
app.include_router(resume.router)
app.include_router(pipeline.router)
app.include_router(stats.router)
