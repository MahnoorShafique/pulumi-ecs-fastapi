from fastapi import FastAPI
from fastapi.responses import JSONResponse
import os
import socket

app = FastAPI(
    title="ECS FastAPI App",
    description="A sample REST API deployed on AWS ECS with Pulumi",
    version="1.0.0",
)


@app.get("/")
def root():
    return {
        "message": "Hello from ECS!",
        "service": "fastapi-ecs-demo",
        "version": "1.0.0",
    }


@app.get("/health")
def health_check():
    """ALB health check endpoint."""
    return {"status": "healthy"}


@app.get("/info")
def info():
    """Returns runtime environment info."""
    return {
        "hostname": socket.gethostname(),
        "environment": os.getenv("APP_ENV", "production"),
        "region": os.getenv("AWS_DEFAULT_REGION", "unknown"),
        "container_id": socket.gethostname(),  # same as hostname in ECS
    }


@app.get("/items/{item_id}")
def get_item(item_id: int, name: str = "default"):
    return {
        "item_id": item_id,
        "name": name,
        "message": f"Item {item_id} retrieved successfully",
    }


@app.post("/items")
def create_item(payload: dict):
    return JSONResponse(
        status_code=201,
        content={
            "message": "Item created",
            "data": payload,
        },
    )