"""
FastAPI application for e-commerce recommendations.
Exposes endpoints for health checks and recommendation strategies.
"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(title="E-Commerce Graph Recommendations API")


@app.get("/health")
async def health():
    """
    Health check endpoint.
    Returns the status of the API.
    """
    return JSONResponse(content={"ok": True})


@app.get("/")
async def root():
    """
    Root endpoint with API information.
    """
    return {
        "name": "E-Commerce Graph Recommendations API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "docs": "/docs"
        }
    }

