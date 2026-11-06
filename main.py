"""Compatibility launcher: python main.py or uvicorn main:app."""
from backend.main import app
from backend.config import config

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=config.HOST, port=config.PORT, reload=config.DEBUG)
