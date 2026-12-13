FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    openssh-client \
    sshpass \
    git \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    fastapi \
    uvicorn \
    requests \
    netmiko \
    ncclient \
    xmltodict \
    ansible \
    ansible-pylibssh

COPY src/ /app/src/
COPY playbooks/ /app/playbooks/
COPY inventories/ /app/inventories/
COPY requirements.yml /app/requirements.yml
COPY ansible.cfg /app/ansible.cfg

RUN ansible-galaxy collection install -r /app/requirements.yml

RUN mkdir -p /app/data/backups /app/logs \
    && useradd --create-home appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8000"]
