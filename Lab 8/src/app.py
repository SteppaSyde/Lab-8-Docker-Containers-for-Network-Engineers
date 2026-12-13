import hmac
import logging
import os
import subprocess
from pathlib import Path
from typing import Literal

import requests
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKUP_DIR = PROJECT_ROOT / "data" / "backups"
LOG_DIR = PROJECT_ROOT / "logs"
LOG_FILE = LOG_DIR / "lab8.log"

LOG_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler(LOG_FILE, encoding="utf-8")],
)
logger = logging.getLogger("lab8")

app = FastAPI(title="Lab 8 FastAPI Ansible Backup")


class BackupRequest(BaseModel):
    targets: list[Literal["cat8k", "cat9k"]] = Field(
        ..., min_length=1, max_length=2
    )


def validate_webhook(token: str | None) -> None:
    configured_token = os.getenv("WEBHOOK_TOKEN", "")
    if not configured_token:
        raise HTTPException(status_code=500, detail="Webhook token is not configured")
    if not token or not hmac.compare_digest(token, configured_token):
        raise HTTPException(status_code=401, detail="Unauthorized")


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.post("/joke")
async def joke(x_webhook_token: str | None = Header(default=None, alias="X-Webhook-Token")):
    validate_webhook(x_webhook_token)
    try:
        response = requests.get(
            "https://official-joke-api.appspot.com/random_joke",
            timeout=10,
        )
        response.raise_for_status()
        joke_data = response.json()
        return {"setup": joke_data["setup"], "punchline": joke_data["punchline"]}
    except (requests.RequestException, KeyError, ValueError) as exc:
        logger.exception("Joke request failed")
        raise HTTPException(status_code=502, detail="Could not retrieve joke") from exc


@app.post("/card/draw")
async def draw_card(
    x_webhook_token: str | None = Header(default=None, alias="X-Webhook-Token"),
):
    validate_webhook(x_webhook_token)
    return {
        "card": "A",
        "suit": "spades",
        "message": "Card drawn",
    }


class DeviceCommandRequest(BaseModel):
    device: str
    command: str


@app.post("/device/command")
async def device_command(
    request: DeviceCommandRequest,
    x_webhook_token: str | None = Header(default=None, alias="X-Webhook-Token"),
):
    validate_webhook(x_webhook_token)
    return {
        "device": request.device,
        "command": request.command,
        "status": "not implemented",
    }


@app.post("/restconf/system")
async def restconf_system(
    x_webhook_token: str | None = Header(default=None, alias="X-Webhook-Token"),
):
    validate_webhook(x_webhook_token)
    return {"status": "not implemented"}


@app.post("/netconf/system")
async def netconf_system(
    x_webhook_token: str | None = Header(default=None, alias="X-Webhook-Token"),
):
    validate_webhook(x_webhook_token)
    return {"status": "not implemented"}


@app.post("/backup/ansible")
async def backup_ansible(
    request: BackupRequest,
    x_webhook_token: str | None = Header(default=None, alias="X-Webhook-Token"),
):
    validate_webhook(x_webhook_token)

    targets = list(dict.fromkeys(request.targets))
    logger.info("BACKUP_CALLED targets=%s", ",".join(targets))

    command = [
        "ansible-playbook",
        "playbooks/backup.yml",
        "--limit",
        ",".join(targets),
    ]

    try:
        result = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
    except FileNotFoundError as exc:
        logger.exception("Ansible executable was not found")
        raise HTTPException(status_code=500, detail="Ansible is not available") from exc
    except subprocess.TimeoutExpired as exc:
        logger.exception("Ansible backup timed out")
        raise HTTPException(status_code=500, detail="Ansible backup timed out") from exc

    if result.returncode != 0:
        logger.error("Ansible backup failed: %s", result.stderr.strip())
        raise HTTPException(status_code=500, detail="Ansible backup failed")

    backups = []
    for hostname in targets:
        backup_file = BACKUP_DIR / f"{hostname}_running_config.txt"
        if not backup_file.is_file() or backup_file.stat().st_size == 0:
            logger.error("Missing or empty backup file: %s", backup_file)
            raise HTTPException(
                status_code=500,
                detail=f"Backup file not created for {hostname}",
            )
        backups.append(
            {
                "hostname": hostname,
                "file": f"/app/data/backups/{hostname}_running_config.txt",
            }
        )

    logger.info("BACKUP_FILES_SAVED")
    logger.info("BACKUP_OK")
    return {
        "status": "success",
        "message": "Backups completed",
        "backups": backups,
    }
