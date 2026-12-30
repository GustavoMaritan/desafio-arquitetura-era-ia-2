"""Base de conhecimento de cada empresa: documentos publicados pelo RH, chunking e indexação."""

import hashlib
import logging
from pathlib import Path

from . import cache, config, db, guard, llm, telemetry

log = logging.getLogger("assistant.knowledge")


def content_hash(title: str, content: str) -> str:
    return hashlib.sha256(f"{title}\n{content}".encode()).hexdigest()


def parse_markdown(text: str, fallback_title: str) -> tuple[str, str]:
    """Separa o front matter (só o campo title é lido) do corpo do documento."""
    title = fallback_title
    body = text
    if text.startswith("---\n"):
        header, _, body = text[4:].partition("\n---\n")
        for line in header.splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "title" and value.strip():
                title = value.strip()
    return title, body.strip()


def chunk(title: str, content: str) -> list[str]:
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in guard.visible(content).splitlines():
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif not line.startswith("# "):
            sections[-1][1].append(line)

    heading = " ".join(guard.visible(title).split())
    chunks = []
    for section, lines in sections:
        body = "\n".join(lines).strip()
        if not body:
            continue
        header = f"# {heading} | {section}" if section else f"# {heading}"
        current = ""
        for paragraph in body.split("\n\n"):
            if current and len(current) + len(paragraph) > config.CHUNK_MAX_CHARS:
                chunks.append(f"{header}\n{current.strip()}")
                current = ""
            current += paragraph + "\n\n"
        if current.strip():
            chunks.append(f"{header}\n{current.strip()}")
    return chunks


def problem(title: str, content: str) -> str | None:
    """O motivo para recusar o documento. Confere também os trechos, na forma em que iriam ao modelo: um documento
    aceito aqui não pode ter um trecho descartado depois."""
    pieces = chunk(title, content)
    return next((reason for text in (f"{title}\n\n{content}", *pieces) if (reason := guard.problem(text))), None)


def publish(tenant_id: str, documents: list[tuple[str, str, str]]) -> dict:
    """Grava os documentos (doc_id, title, content) e o índice juntos. Se o provider falhar, nada muda."""
    with (telemetry.span("knowledge.publish", app__tenant_id=tenant_id), db.connect() as conn, conn.transaction()):
        _lock(conn, tenant_id)
        for doc_id, title, content in documents:
            conn.execute(
                "INSERT INTO documents (tenant_id, doc_id, title, content, content_hash) VALUES (%s, %s, %s, %s, %s) "
                "ON CONFLICT (tenant_id, doc_id) DO UPDATE SET title = EXCLUDED.title, content = EXCLUDED.content, "
                "content_hash = EXCLUDED.content_hash, updated_at = NOW()",
                (tenant_id, doc_id, title, content, content_hash(title, content)),
            )
        return _reindex(conn, tenant_id)


def remove(tenant_id: str, doc_id: str) -> dict | None:
    """Apaga o documento e tudo o que saiu dele. Não chama o provider: uma revogação não pode depender dele."""
    with (telemetry.span("knowledge.remove", app__tenant_id=tenant_id), db.connect() as conn, conn.transaction()):
        _lock(conn, tenant_id)
        if not conn.execute("DELETE FROM documents WHERE tenant_id = %s AND doc_id = %s",
                            (tenant_id, doc_id)).rowcount:
            return None
        conn.execute("DELETE FROM chunks WHERE tenant_id = %s AND doc_id = %s", (tenant_id, doc_id))
        _invalidate_answers(conn, tenant_id)
        kept = conn.execute("SELECT doc_id FROM documents WHERE tenant_id = %s ORDER BY doc_id",
                            (tenant_id,)).fetchall()
    return {"indexed": [], "unchanged": [row[0] for row in kept], "removed": [doc_id]}


def list_documents(tenant_id: str) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute("SELECT doc_id, title, updated_at FROM documents WHERE tenant_id = %s ORDER BY doc_id",
                            (tenant_id,)).fetchall()
    return [{"doc_id": r[0], "title": r[1], "updated_at": r[2].isoformat()} for r in rows]


def revision(tenant_id: str) -> int:
    with db.connect() as conn:
        row = conn.execute("SELECT revision FROM knowledge_revision WHERE tenant_id = %s", (tenant_id,)).fetchone()
    return row[0] if row else 0


def _lock(conn, tenant_id: str) -> None:
    """Uma mudança de cada vez na base de cada empresa, até o fim da transação."""
    conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (tenant_id,))


def _invalidate_answers(conn, tenant_id: str) -> None:
    """Sobe a revisão da base e apaga as respostas guardadas. A revisão entra no escopo do cache, então uma pergunta
    que já estava em andamento não grava resposta velha para as próximas."""
    conn.execute("INSERT INTO knowledge_revision (tenant_id, revision) VALUES (%s, 1) "
                 "ON CONFLICT (tenant_id) DO UPDATE SET revision = knowledge_revision.revision + 1", (tenant_id,))
    cache.purge(conn, tenant_id)


def _reindex(conn, tenant_id: str) -> dict:
    """Deixa o índice igual aos documentos da empresa: indexa os novos e alterados e apaga os que sumiram."""
    summary = {"indexed": [], "unchanged": [], "removed": []}
    documents = conn.execute("SELECT doc_id, title, content, content_hash FROM documents WHERE tenant_id = %s "
                             "ORDER BY doc_id", (tenant_id,)).fetchall()
    indexed = {r[0]: r[1] for r in conn.execute(
        "SELECT DISTINCT doc_id, doc_hash FROM chunks WHERE tenant_id = %s", (tenant_id,)).fetchall()}

    for doc_id in sorted(indexed.keys() - {d[0] for d in documents}):
        conn.execute("DELETE FROM chunks WHERE tenant_id = %s AND doc_id = %s", (tenant_id, doc_id))
        summary["removed"].append(doc_id)

    for doc_id, title, content, doc_hash in documents:
        pieces = [] if indexed.get(doc_id) == doc_hash else chunk(title, content)
        if not pieces and indexed.get(doc_id, doc_hash) == doc_hash:  # sem mudança, ou sem nenhum texto a indexar
            summary["unchanged"].append(doc_id)
            continue
        vectors = llm.embed(pieces) if pieces else []
        conn.execute("DELETE FROM chunks WHERE tenant_id = %s AND doc_id = %s", (tenant_id, doc_id))
        for ordinal, (text, vector) in enumerate(zip(pieces, vectors)):
            conn.execute(
                "INSERT INTO chunks (tenant_id, doc_id, doc_hash, ordinal, title, content, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
                (tenant_id, doc_id, doc_hash, ordinal, title, text, db.vector_literal(vector)),
            )
        summary["indexed"].append(doc_id)

    if summary["indexed"] or summary["removed"]:
        _invalidate_answers(conn, tenant_id)
    log.info("reindex tenant=%s %s", tenant_id, summary)
    return summary


def seed() -> None:
    """Carrega a base inicial de cada empresa quando o banco está vazio."""
    with db.connect() as conn:
        if conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] > 0:
            return
    base = Path(config.KNOWLEDGE_BASE_DIR)
    for tenant_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        publish(tenant_dir.name, [(path.stem, *parse_markdown(path.read_text(encoding="utf-8"), path.stem))
                                  for path in sorted(tenant_dir.glob("*.md"))])
