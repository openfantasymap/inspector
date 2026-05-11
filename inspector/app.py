"""FastAPI surface for inspector."""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from fastapi import FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel

from inspector import llm


class _Settings:
    def __init__(self) -> None:
        try:
            self.api_key = os.environ["INSPECTOR_OPENAI_API_KEY"]
            self.model = os.environ["INSPECTOR_OPENAI_MODEL"]
        except KeyError as exc:
            raise RuntimeError(f"missing required env var: {exc.args[0]}") from exc
        self.base_url = os.environ.get(
            "INSPECTOR_OPENAI_BASE_URL", "https://openrouter.ai/api/v1"
        )
        self.default_temperature = float(os.environ.get("INSPECTOR_TEMPERATURE", "0.7"))


@lru_cache
def _settings() -> _Settings:
    return _Settings()


@lru_cache
def _client() -> OpenAI:
    s = _settings()
    return OpenAI(api_key=s.api_key, base_url=s.base_url)


class InspectReq(BaseModel):
    obj: str
    world_facts: str = ""
    perspective: str = "Human adult"
    context: str = "generic"
    model: str | None = None
    temperature: float | None = None


class InspectResp(BaseModel):
    affordances: list[dict[str, Any]]
    model: str


def create_app() -> FastAPI:
    app = FastAPI(
        title="inspector",
        version="0.1.0",
        description="Affordance extraction from object / situation descriptions.",
    )

    @app.get("/")
    def root():
        return {"service": "inspector", "version": "0.1.0", "endpoints": [
            "POST /inspect",
            "GET  /healthz",
        ]}

    @app.get("/healthz")
    def healthz():
        _settings()
        return {"status": "ok"}

    @app.post("/inspect", response_model=InspectResp)
    def inspect(req: InspectReq):
        s = _settings()
        model = req.model or s.model
        try:
            affordances = llm.inspect_affordances(
                client=_client(),
                model=model,
                obj=req.obj,
                world_facts=req.world_facts,
                perspective=req.perspective,
                context=req.context,
                temperature=req.temperature if req.temperature is not None else s.default_temperature,
            )
        except llm.InspectError as exc:
            raise HTTPException(status_code=502, detail=f"model produced invalid JSON: {exc}") from exc
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=502, detail=f"upstream LLM error: {exc}") from exc
        return InspectResp(affordances=affordances, model=model)

    return app


app = create_app()


def main() -> None:
    import uvicorn
    uvicorn.run(
        "inspector.app:app",
        host=os.environ.get("INSPECTOR_HOST", "0.0.0.0"),
        port=int(os.environ.get("INSPECTOR_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
