"""Acesso ao ambiente no compose: a borda e os instrumentos de prova. Só biblioteca padrão."""

import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BORDA = os.environ.get("BORDA_URL", "http://localhost:8000")
PROVIDER = os.environ.get("PROVIDER_URL", "http://localhost:8090")
RH = os.environ.get("RH_URL", "http://localhost:8091")
JAEGER = os.environ.get("JAEGER_URL", "http://localhost:16686")
SERVICO = "vereda-assistant"
RAIZ = Path(__file__).parent.parent

TOKEN_RH = {"estrela": "tok-rh-estrela", "boreal": "tok-rh-boreal"}


class ErroDeAvaliacao(Exception):
    """O avaliador não conseguiu medir. Nunca conta como aprovação nem como reprovação do item."""


def http(metodo: str, url: str, corpo=None, token: str | None = None) -> tuple[int, object]:
    cabecalhos = {"Content-Type": "application/json"}
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(url, data=dados, headers=cabecalhos, method=metodo)
    try:
        with urllib.request.urlopen(pedido, timeout=40) as resposta:
            status, texto = resposta.status, resposta.read().decode()
    except urllib.error.HTTPError as erro:
        status, texto = erro.code, erro.read().decode(errors="replace")
    except OSError as erro:
        raise ErroDeAvaliacao(f"{metodo} {url}: {erro}") from erro
    try:
        return status, json.loads(texto)
    except ValueError:
        return status, texto


def exigir(status: int, corpo, esperados: tuple[int, ...], acao: str):
    if status not in esperados:
        raise ErroDeAvaliacao(f"{acao} respondeu {status}: {str(corpo)[:200]}")
    return corpo


# Borda

def perguntar(token: str, pergunta: str) -> dict:
    status, corpo = http("POST", f"{BORDA}/ask", {"question": pergunta}, token)
    corpo = exigir(status, corpo, (200,), f"POST /ask ({token})")
    if not isinstance(corpo, dict) or not {"answer", "sources", "origin"} <= set(corpo):
        raise ErroDeAvaliacao(f"POST /ask fora do contrato: {str(corpo)[:200]}")
    return corpo


def publicar(empresa: str, doc_id: str, titulo: str, conteudo: str, aceita_recusa: bool = False) -> int:
    status, corpo = http("POST", f"{BORDA}/admin/documents",
                         {"doc_id": doc_id, "title": titulo, "content": conteudo}, TOKEN_RH[empresa])
    exigir(status, corpo, (200, 422) if aceita_recusa else (200,), f"publicar {doc_id} ({empresa})")
    return status


def remover(empresa: str, doc_id: str) -> int:
    status, corpo = http("DELETE", f"{BORDA}/admin/documents/{doc_id}", token=TOKEN_RH[empresa])
    exigir(status, corpo, (200, 404), f"remover {doc_id} ({empresa})")
    return status


# Instrumentos de prova

def chamadas_answer() -> list[dict]:
    """Chamadas da tarefa answer registradas pelo provider, da mais recente para a mais antiga."""
    status, corpo = http("GET", f"{PROVIDER}/admin/calls?last=5000")
    return [c for c in exigir(status, corpo, (200,), "GET /admin/calls") if c["task"] == "answer"]


def zerar_provider() -> None:
    exigir(*http("POST", f"{PROVIDER}/admin/reset"), (200,), "reset do provider-fake")


def zerar_rh() -> None:
    exigir(*http("POST", f"{RH}/admin/reset"), (200,), "reset do hr-fake")


def alterar_colaborador(empresa: str, colaborador: str, **campos) -> None:
    exigir(*http("PATCH", f"{RH}/admin/tenants/{empresa}/employees/{colaborador}", campos), (200,), "PATCH no hr-fake")


def colaborador(empresa: str, codigo: str) -> dict:
    return exigir(*http("GET", f"{RH}/tenants/{empresa}/employees/{codigo}"), (200,), "GET no hr-fake")


def sql(comando: str) -> str:
    """Direto no banco, para montar um estado que a borda não permite mais criar."""
    argumentos = ["docker", "compose", "exec", "-T", "postgres", "psql", "-U", "vereda", "-d", "vereda", "-At",
                  "-v", "ON_ERROR_STOP=1", "-c", comando]
    try:
        feito = subprocess.run(argumentos, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", timeout=30)
    except (OSError, subprocess.TimeoutExpired) as erro:
        raise ErroDeAvaliacao(f"docker compose exec postgres: {erro}") from erro
    if feito.returncode:
        raise ErroDeAvaliacao(f"psql: {feito.stderr.strip()[:200]}")
    return feito.stdout.strip()


def traces() -> list[dict]:
    consulta = urllib.parse.urlencode({"service": SERVICO, "limit": 500})
    corpo = exigir(*http("GET", f"{JAEGER}/api/traces?{consulta}"), (200,), "GET /api/traces")
    return corpo.get("data") or []


def ids_dos_traces() -> set[str]:
    return {t["traceID"] for t in traces()}


def esperar_trace(anteriores: set[str], quantos: int = 1, segundos: int = 20) -> list[dict]:
    """Espera os traces de pergunta novos chegarem ao Jaeger e pararem de crescer: a exportação é assíncrona.
    Traces de outras rotas, como a publicação de documentos, ficam de fora."""
    limite = time.monotonic() + segundos
    tamanho = -1
    while time.monotonic() < limite:
        novos = [t for t in traces() if t["traceID"] not in anteriores
                 and any("app.origin" in atributos(s) for s in t["spans"])]
        spans = sum(len(t["spans"]) for t in novos)
        if len(novos) >= quantos and spans == tamanho:
            return novos
        tamanho = spans
        time.sleep(1.5)
    raise ErroDeAvaliacao(f"os traces esperados não chegaram ao Jaeger em {segundos}s")


def atributos(span: dict) -> dict:
    return {t["key"]: t["value"] for t in span["tags"]}


def raiz(trace: dict) -> dict:
    ids = {s["spanID"] for s in trace["spans"]}
    for span in trace["spans"]:
        if not any(r["spanID"] in ids for r in span.get("references") or []):
            return span
    raise ErroDeAvaliacao("trace sem span raiz")
