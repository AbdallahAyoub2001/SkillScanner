import logging
import os
from contextlib import asynccontextmanager
from time import perf_counter
from fastapi import FastAPI, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.responses import JSONResponse
from .model import ModelService
from .uploads import MAX_BYTES, MAX_FILES, validate_files

logger = logging.getLogger(__name__)


class BodyLimit:
    """Bound bytes before multipart parsing, including chunked requests."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        total = 0

        async def limited_receive():
            nonlocal total
            message = await receive()
            total += len(message.get("body", b""))
            if total > MAX_BYTES + 256 * 1024:
                raise HTTPException(413, "Upload exceeds the 10 MB limit.")
            return message

        await self.app(scope, limited_receive, send)


@asynccontextmanager
async def lifespan(app):
    app.state.model = ModelService(os.getenv("MODEL_PATH", "models/skill_classifier.joblib"))
    yield


app = FastAPI(title="Skill Scanner API", version="0.1.0", lifespan=lifespan)
app.add_middleware(BodyLimit)


@app.get("/api/health")
def health(request: Request):
    return {"status": "ok", "model_status": request.app.state.model.status}


@app.get("/api/ready")
def ready(request: Request):
    available = request.app.state.model.status == "ready"
    return JSONResponse({"ready": available}, status_code=200 if available else 503)


async def read_skill(request: Request):
    async with request.form(
        max_files=MAX_FILES, max_fields=0, max_part_size=MAX_BYTES
    ) as form:
        files = []
        total = 0
        for key, value in form.multi_items():
            if key != "files" or not isinstance(value, UploadFile):
                raise HTTPException(422, "Use multipart file fields named files.")
            content = await value.read(MAX_BYTES + 1)
            total += len(content)
            if total > MAX_BYTES:
                raise HTTPException(413, "The complete skill must be 10 MB or smaller.")
            files.append((value.filename, content))
        return await run_in_threadpool(validate_files, files)


@app.post("/api/validate")
async def validate(request: Request):
    skill = await read_skill(request)
    return {
        "name": skill["name"],
        "files": [{"path": d["path"], "size": d["size"]} for d in skill["documents"]],
    }


@app.post("/api/analyze")
async def analyze(request: Request):
    skill = await read_skill(request)
    model = request.app.state.model
    if model.status != "ready":
        raise HTTPException(
            503,
            "The trained model is not connected. Ask the project team to configure it.",
        )
    start = perf_counter()
    try:
        result = await run_in_threadpool(model.predict, skill["documents"])
    except Exception:
        logger.exception("Model inference failed")
        raise HTTPException(
            503,
            "The model could not analyze this skill. Check model compatibility on the server.",
        )
    return {
        **result,
        "name": skill["name"],
        "file_count": len(skill["documents"]),
        "duration_ms": round((perf_counter() - start) * 1000),
    }
