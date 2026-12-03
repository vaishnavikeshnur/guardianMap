import os
import secrets
import requests

from fastapi import FastAPI, Header, HTTPException

app = FastAPI()

TOKEN = os.environ["OLLAMA_PROXY_TOKEN"]


@app.post("/api/chat")
def protected_chat(
    payload: dict,
    authorization: str = Header(default="")
):
    expected = f"Bearer {TOKEN}"

    if not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        response = requests.post(
            "http://127.0.0.1:11434/api/chat",
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Local Ollama is unavailable."
        )

import os
import secrets
import requests

from fastapi import FastAPI, Header, HTTPException

app = FastAPI()

TOKEN = os.environ["OLLAMA_PROXY_TOKEN"]


@app.post("/api/chat")
def protected_chat(payload: dict, authorization: str = Header(default="")):
    expected = f"Bearer {TOKEN}"

    if not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        response = requests.post(
            "http://127.0.0.1:11434/api/chat", json=payload, timeout=120
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        raise HTTPException(status_code=502, detail="Local Ollama is unavailable.")
