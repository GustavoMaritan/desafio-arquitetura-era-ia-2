import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, db, guard, hr, knowledge, llm, retrieval, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("assistant.main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    with telemetry.span("ask", app__tenant_id=tenant_id, app__employee_id=x_employee_id or "") as span:
        telemetry.capture(span, "app.question", body.question)
        response, origin = answer(tenant_id, x_employee_id, body.question)
        span.set_attribute("app.origin", origin)
        telemetry.capture(span, "app.answer", response["answer"])
        return {**response, "origin": origin}


def answer(tenant_id: str, employee_id: str | None, question: str) -> tuple[dict, str]:
    # Resposta sobre a própria pessoa muda no sistema de RH sem aviso: não lê nem grava cache.
    personal = hr.is_personal(question)
    # O escopo é fixado antes da busca. Se a base mudar no meio, a resposta fica presa à revisão antiga.
    scope = cache.scope(tenant_id, knowledge.revision(tenant_id))

    with telemetry.span("cache.exact") as span:
        cached = None if personal else cache.get_exact(scope, question)
        span.set_attribute("app.cache.result", "bypass" if personal else "hit" if cached else "miss")
    if cached is not None:
        return cached, "exact_cache"

    embedding = llm.embed([question])[0]
    if not personal:
        with telemetry.span("cache.semantic") as span:
            semantic = cache.get_semantic(scope, embedding)
            span.set_attribute("app.cache.result", "hit" if semantic else "miss")
            if semantic is not None:
                span.set_attribute("app.semantic_similarity", semantic[1])
                return semantic[0], "semantic_cache"

    employee = None
    if employee_id and personal:
        with telemetry.span("hr.employee"):
            employee = hr.get_employee(tenant_id, employee_id)
    with telemetry.span("retrieval.search") as span:
        found = retrieval.search(tenant_id, embedding)
        chunks = [c for c in found if guard.problem(c["content"]) is None]
        span.set_attribute("app.retrieval.documents", [c["doc_id"] for c in chunks])
        span.set_attribute("app.guard.dropped_chunks", len(found) - len(chunks))

    text, cited = parse_model_output(llm.chat(build_messages(tenant_id, question, chunks, employee)))

    titles = {c["doc_id"]: c["title"] for c in chunks}
    sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
               if doc_id in titles]
    response = {"answer": text, "sources": sources}
    if not personal:
        with telemetry.span("cache.store"):
            cache.put_exact(tenant_id, scope, question, response)
            cache.put_semantic(tenant_id, scope, question, embedding, response)
    return response, "model"


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if reason := guard.problem(f"{body.title}\n\n{body.content}"):
        log.warning("documento recusado tenant=%s doc_id=%s motivo=%s", tenant_id, body.doc_id, reason)
        raise HTTPException(status_code=422, detail=f"documento recusado: {reason}")
    knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}
