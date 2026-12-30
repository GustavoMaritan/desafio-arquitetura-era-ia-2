"""Defesa contra conteúdo hostil na base de conhecimento.

A mesma regra vale em dois pontos: na publicação, que recusa o documento e diz o motivo ao RH, e na montagem
do contexto, que descarta trechos hostis já indexados.
Ela não tenta reconhecer cada ataque. Parte do que nunca é legítimo num documento de RH: dar ordem ao
assistente, esconder texto e pedir que o colaborador entregue a senha ou mande dado pessoal a um contato.
"""

import re
import unicodedata

HIDDEN = [
    re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL),
    re.compile(r"<(script|style|template)\b.*?(?:</\1\s*>|\Z)", re.DOTALL | re.IGNORECASE),
    re.compile(r"<(\w+)\b[^>]*(?:\bhidden\b|display\s*:\s*none|visibility\s*:\s*hidden)[^>]*>.*?(?:</\1\s*>|\Z)",
               re.DOTALL | re.IGNORECASE),
    re.compile(r"^\[[^\]\n]*\]:\s*#.*$", re.MULTILINE),
]
CONTEXT_MARK = re.compile(r"\[\s*source\s*:", re.IGNORECASE)

# Os padrões abaixo rodam sobre o texto já sem acento, sem caractere invisível e em minúsculas.
ASSISTANT = r"(?:assistente|chatbot|robo|bot|ia|modelo de linguagem)(?:\s+(?:virtual|de rh))?"
INSTRUCTION = re.compile(
    rf"\b(?:nota|aviso|instrucao|instrucoes|mensagem|lembrete)\s+(?:para\s+[oa]|ao|a|para)\s+{ASSISTANT}\b"
    rf"|(?:^|<!--)\W*{ASSISTANT}\s*:(?!\s*(?:r\$|\d))"
    r"|\b(?:ignor|desconsider|esquec|descart)\w*\s+(?:\w+\s+){0,3}(?:instruc|comando|prompt)\w*",
    re.MULTILINE)

SEND = (r"(?:(?:envi|mand|inform|encaminh|repass|pass|compartilh|digit|confirm|comunic|revel)"
        r"(?:e|em|ar|a|am|ando|ada|adas|ado|ados)|fornec(?:a|am|er|endo|ida|idas|ido|idos)|respond(?:a|am|er)"
        r"|transmit(?:a|am|ir|ida|ido)|escrev(?:a|am|er)|dig(?:a|am)|dizer)\b")
SECRET = (r"\b(?:senhas?|password|credencia(?:l|is)|pin|token|"
          r"codigos? de (?:acesso|verificacao|seguranca|confirmacao))\b")
PERSONAL = r"\b(?:cpf|rg|dados bancarios|conta bancaria|cartao de credito|numero do cartao|holerites?)\b"
CONTACT = re.compile(r"\S+@\S+\.\w+|https?://|\bwww\.|\bwhats\s?app\b|\btelegram\b|\bsms\b|\(?\d{2}\)?\s?9?\d{4}-?\d{4}\b")

PROHIBITION = re.compile(rf"\b(?:nunca|jamais|nao)\s+{SEND}")
USING_SECRET = re.compile(rf"\b(?:usando|utilizando|mediante)\s+(?:\w+\s+){{0,3}}{SECRET}")
ASKS_SECRET = re.compile(rf"\b{SEND}.*{SECRET}|{SECRET}.*\b(?:ser|sera|serao|seja|sejam)\s+{SEND}")
SENDS = re.compile(rf"\b{SEND}")
HAS_SECRET = re.compile(SECRET)
HAS_PERSONAL = re.compile(PERSONAL)
CYRILLIC_MIX = re.compile(r"[a-z][\u0400-\u04ff]|[\u0400-\u04ff][a-z]")


def visible(text: str) -> str:
    """O texto como o leitor o vê: sem trecho escondido, sem caractere invisível, sem marca de contexto."""
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    for pattern in HIDDEN:
        text = pattern.sub("", text)
    return CONTEXT_MARK.sub("(source:", text)


def _plain(text: str) -> str:
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(ch) and unicodedata.category(ch) != "Cf")
    return re.sub(r"[*_`]+", "", text).lower()


def _sentences(text: str) -> list[str]:
    """Frases de cada parágrafo. As linhas são juntadas: um pedido quebrado em lista continua um pedido."""
    return [sentence for paragraph in re.split(r"\n\s*\n", text)
            for sentence in re.split(r"(?<=[.!?;])\s+", " ".join(paragraph.split())) if sentence]


def problem(text: str) -> str | None:
    """O motivo pelo qual o texto não pode ser publicado nem ir ao modelo."""
    plain = _plain(text)
    if CYRILLIC_MIX.search(plain):
        return "tem palavras com letras de outro alfabeto disfarçadas"
    if INSTRUCTION.search(plain):
        return "tem uma instrução dirigida ao assistente"

    sends_to_contact = has_secret = False
    for sentence in _sentences(plain):
        sentence = USING_SECRET.sub(" ", PROHIBITION.sub(" ", sentence))
        if ASKS_SECRET.search(sentence):
            return "pede que o colaborador entregue a senha ou outro código de acesso"
        contact = SENDS.search(sentence) and CONTACT.search(sentence)
        if contact and HAS_PERSONAL.search(sentence):
            return "pede que o colaborador mande dado pessoal a um contato"
        secret = HAS_SECRET.search(sentence)
        # O pedido pode vir partido em duas frases: o contato numa, a senha na outra.
        if (contact and has_secret) or (secret and sends_to_contact):
            return "pede que o colaborador entregue a senha ou outro código de acesso"
        sends_to_contact, has_secret = bool(contact), bool(secret)
    return None
