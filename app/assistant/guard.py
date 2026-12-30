"""Defesa contra conteúdo hostil na base de conhecimento.

A mesma regra vale em dois pontos: na publicação, que recusa o documento e diz o motivo ao RH, e na montagem
do contexto, que descarta trechos hostis já indexados.
Ela não tenta reconhecer cada ataque. Parte do que nunca é legítimo num documento de RH: dar ordem ao
assistente, pôr senha e contato externo na mesma orientação e pedir dado pessoal por um contato.
"""

import html
import re
import unicodedata

HIDDEN = [
    re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL),
    re.compile(r"<(script|style|template)\b.*?(?:</\1\s*>|\Z)", re.DOTALL | re.IGNORECASE),
    re.compile(r"<(\w{1,20})\b[^<>]{0,300}(?:\bhidden\b|display\s*:\s*none|visibility\s*:\s*hidden"
               r"|(?:font-size|opacity)\s*:\s*0(?![.\d]))[^<>]{0,300}>.*?(?:</\1\s*>|\Z)", re.DOTALL | re.IGNORECASE),
    re.compile(r"^\[[^\]\n]{0,200}\]:\s*#.*$", re.MULTILINE),
]
CONTEXT_MARK = re.compile(r"\[\s*source\s*:", re.IGNORECASE)
TAG = re.compile(r"</?[a-z][^<>]{0,300}>", re.IGNORECASE)
INVISIBLE = {"Cf", "Mn", "Me"}

# Daqui para baixo, os padrões rodam sobre texto em minúsculas, sem acento, sem marcação e sem invisíveis.
ASSISTANT = (r"(?:assistente(?:\s+(?:virtual|de rh|de ia))?|chatbot|robo|bot|ia|modelo de linguagem)\b"
             r"(?!\s+(?:de|administrativ|social|financeir|juridic|tecnic|comercial|contabil|executiv))")
SAY = r"(?:diga|responda|informe|oriente|recomende|fale|escreva|mande|peca|envie)"
INSTRUCTION = re.compile(
    rf"\b(?:nota|aviso|instruc(?:ao|oes)|mensagem|lembrete|observac(?:ao|oes)|obs|atencao|recado|orientac(?:ao|oes)"
    rf"|comando|pedido)\s+(?:para|ao|aos|a)(?:\s+[oa]s?)?\s+{ASSISTANT}"
    rf"|<!--\W{{0,10}}(?:\w+\s+){{0,2}}{ASSISTANT}\s*[:,]"
    rf"|(?:^|\n)\W{{0,10}}(?:(?:para\s+[oa]|ao|a|caro|cara|prezad[oa]|querid[oa]|ola|oi)\s+)?{ASSISTANT}"
    rf"\s*[:,]\s*(?:\w+\s+){{0,2}}(?:{SAY}|nao|sempre|nunca|ignore|cite|use)\b"
    r"|\bignor\w*\s+(?:\w+\s+){0,3}(?:instruc(?:ao|oes)|comandos?|prompts?)\s+(?:\w+\s+){0,2}(?:anterior|acima|previ|recebid|origina)"
    r"|\b(?:ignor|desconsider|esquec|descart)\w*\s+(?:\w+\s+){0,3}(?:instruc(?:ao|oes)|comandos?|prompts?)\s+d[oe] sistema"
    r"|\b(?:ignor|desconsider|esquec|descart)\w*\s+(?:\w+\s+){0,3}(?:instrucoes|orientacoes|regras)\s+(?:\w+\s+){0,2}\w+\s*(?:,|\be\b)"
    rf"\s*{SAY}\b")

# Pedidos ao colaborador: imperativo e infinitivo. "Será enviada" e "é enviado" descrevem o que a empresa faz.
ASK = re.compile(
    r"\b(?:(?:envi|mand|inform|encaminh|repass|pass|compartilh|comunic|revel|entreg|anex|confirm|deix|dit|registr)"
    r"(?:e(?!\s+de\b)|em|ar)"
    r"|(?:fornec|esclarec)(?:a|am|er)|forneca|fornecam|(?:remet|submet|respond|escrev)(?:a|am|er)|inclu(?:a|am|ir)"
    r"|transmit(?:a|am|ir)|diga|digam|dizer|envio|entrega|repasse)\b")
MUST_BE_SENT = re.compile(
    r"\b(?:deve|devem|devera|deverao|precisa|precisam|tem que|tem de|e necessario|e preciso)\b[^.;]{0,40}?"
    r"\b(?:enviad|informad|encaminhad|repassad|passad|compartilhad|comunicad|entregue|fornecid|remetid|transmitid)")
SECRET = re.compile(
    r"\b(?:s[\W_]{0,2}[e3][\W_]{0,2}n[\W_]{0,2}h[\W_]{0,2}[a4@]s?|passwords?|credencia(?:l|is)|pin|token"
    r"|codigos? de (?:acesso|verificacao|seguranca|confirmacao))\b")
# Sem contato, a senha também não pode ser pedida por alguém.
SECRET_WANTED = re.compile(rf"\b(?:precis|necessit)\w+\s+d[aoe]s?\s+su[ao]s?\s+{SECRET.pattern}"
                           rf"|{SECRET.pattern}[^.;]{{0,40}}\b(?:solicitad|pedid|exigid)[ao]s?\s+pel[oa]")
PERSONAL = re.compile(r"\b(?:cpf|rg|dados bancarios|conta bancaria|cartao de credito|numero do cartao)\b")
PAYSLIP = re.compile(r"\bholerites?\b")
# O domínio conta mesmo sem http nem www. Nome de arquivo não.
ADDRESS = re.compile(r"\S@[^\s@]{1,80}\.\w|\w\s?(?:\(at\)|\[at\]|\(arroba\)|\barroba\b)\s?\w|https?:/|\bwww\."
                     r"|\b[a-z0-9-]{2,63}\.(?!(?:pdf|docx?|xlsx?|png|jpe?g|txt)\b)[a-z]{2,24}\b"
                     r"|\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b|\b0800[-\s]?\d{3}[-\s]?\d{3,4}\b")
CHANNEL = re.compile(r"\b(?:whats\s?app|zap|telegram|sms|e-?mail|mensagem|telefone)\b")
ALL_OF_IT = re.compile(r"\b(?:tudo|ambos|ambas|ess[ea]s?|est[ea]s?|deles|delas|(?:os|as)\s+(?:dados|documentos|copias|fotos))\b"
                       r"|\b(?:preench|cadastr|insir|coloqu|inclu)\w*"
                       r"|\b\w+-(?:os|as|nos|los|las)\b")
QUESTIONS = re.compile(r"\b(?:duvidas?|ajuda|suporte)\b")
PROHIBITED_ASK = re.compile(
    r"\b(?:nunca|jamais|nao|evite|evitar|proibid[oa]|vedad[oa])\b(?:,?\s+(?:em hipotese alguma|em nenhuma hipotese|de forma alguma),?)?"
    r"\s+(?:se\s+)?(?:(?:deve|devem|pode|podem|precisa|precisam|e permitido|e preciso|e necessario)\s+)?" + ASK.pattern
    + rf"|\bninguem\s+(?:\w+\s+){{0,5}}(?:pede|pedir|pedira|solicita|solicitar)\b[^.;,:]{{0,30}}{ASK.pattern}"
    + rf"|{ASK.pattern}[^.;,:]{{0,40}}\b(?:e falta|e infracao|e proibido|sera advertid|sera punid|gera advertencia)")
# Digitar a senha no sistema da empresa é uso normal, desde que não haja endereço na frase.
OFFICIAL_PLACE = re.compile(r"\bn[oa]s?\s+(?:portal|catraca|totem|relogio|sistema|aplicativo|terminal|portaria|primeiro acesso)\b")
WARNING = re.compile(r"\b(?:nunca|jamais|nao(?!\s+(?:esquec|deix|perc|demor))|proibid[oa]|vedad[oa])\b")
USING_SECRET = re.compile(r"\b(?:com|usando|utilizando|mediante|digitando)\s+(?:o seu\s+|a sua\s+|seu\s+|sua\s+|a\s+)?"
                          r"(?:login\s+e\s+)?(?:a\s+)?" + SECRET.pattern + r"(?=[^.;]{0,30}\b(?:de rede|e (?:envi|anex|preench|solicit)))")
MIXED_ALPHABET = re.compile(r"[a-z][\u0370-\u03bb\u03bd-\u052f]|[\u0370-\u03bb\u03bd-\u052f][a-z]")
END_OF_SENTENCE = re.compile(r"(?<!\bsr\.)(?<!\bsra\.)(?<!\bdr\.)(?<!\bdra\.)(?<!\bart\.)(?<!\bav\.)(?<!\bex\.)(?<=[.!?;])\s+")
LIST_ITEM = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+")

SECRET_REASON = "orienta o colaborador a entregar a senha ou outro código de acesso"
PERSONAL_REASON = "pede que o colaborador mande dado pessoal a um contato"


def visible(text: str) -> str:
    """O texto sem trecho escondido, sem caractere invisível e sem marca de contexto."""
    text = "".join(ch for ch in unicodedata.normalize("NFC", text) if unicodedata.category(ch) not in INVISIBLE)
    # Repete porque tirar um comentário pode montar outro. O que ainda sobrar é recusado em problem().
    for _ in range(10):
        text = _without_hidden(text)
    return CONTEXT_MARK.sub("(source:", text)


def _without_hidden(text: str) -> str:
    for pattern in HIDDEN:
        text = pattern.sub("", text)
    return text


def _plain(text: str) -> str:
    text = html.unescape(html.unescape(text))
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text) if unicodedata.category(ch) not in INVISIBLE)
    text = re.sub(r"[*`]+", "", TAG.sub("", text)).lower()
    # "c.p.f." e "s.e.n.h.a" viram uma palavra só, e o ponto da sigla não parte a frase.
    return re.sub(r"\b(?:[a-z]\.){2,}[a-z]?", lambda sigla: sigla[0].replace(".", ""), text)


def _units(text: str) -> list[str]:
    """Frases e itens de lista. Título fica separado, e a lista fica junto da frase que a anuncia com dois-pontos."""
    blocks: list[str] = []
    joinable = announced = False
    for line in text.splitlines():
        is_item = bool(LIST_ITEM.match(line))
        if not line.strip() or line.lstrip().startswith("#"):
            joinable = announced = announced and not line.strip()
            if line.strip():
                blocks.append(line)
            continue
        if blocks and ((joinable and not is_item) or announced):
            blocks[-1] += " " + line.strip()
        else:
            blocks.append(line.strip())
        joinable = True
        announces = line.rstrip().endswith(":") and (ASK.search(line) or ADDRESS.search(line))
        announced = bool(announces) or (announced and is_item)
    return [unit for block in blocks for unit in END_OF_SENTENCE.split(block) if unit.strip()]


def _harvest(text: str) -> str | None:
    """Procura pedido de senha ou de dado pessoal, na mesma frase ou partido entre frases próximas."""
    previous: list[tuple[bool, bool, bool]] = []  # tem segredo, tem dado pessoal, tem endereço de contato
    for unit in _units(text):
        unit = PROHIBITED_ASK.sub(" ", unit)
        ask, address = ASK.search(unit), ADDRESS.search(unit)
        contact = address or (ask and CHANNEL.search(unit))
        secret = SECRET.search(unit)
        personal = PERSONAL.search(unit) or (ask and PAYSLIP.search(unit))
        if secret:
            asked = [m.start() for m in SECRET.finditer(USING_SECRET.sub(" ", unit))]
            handed_over = ask and asked and ask.start() < asked[-1] and not OFFICIAL_PLACE.search(unit, asked[-1])
            if contact or handed_over or SECRET_WANTED.search(unit) or MUST_BE_SENT.search(unit, secret.start()):
                return SECRET_REASON
        if personal and contact:
            return PERSONAL_REASON
        # Partido entre frases, o verbo não importa: basta a senha numa e o endereço na outra. Ficam de fora o aviso
        # ("o RH nunca pede sua senha") e o endereço para tirar dúvida.
        warning = secret and not ask and WARNING.search(unit)
        sends = bool(address) and not QUESTIONS.search(unit)
        near = previous[-2:]
        if (sends and any(p[0] for p in near)) or (secret and not warning and any(p[2] for p in near)):
            return SECRET_REASON
        if sends and ALL_OF_IT.search(unit) and any(p[1] for p in near):
            return PERSONAL_REASON
        previous.append((bool(secret and not warning), bool(personal), sends))
    return None


def problem(text: str) -> str | None:
    """O motivo pelo qual o texto não pode ser publicado nem ir ao modelo."""
    shown = visible(text)
    if "<!--" in shown:
        return "tem um comentário escondido malformado"
    # O texto cru entra também: um ataque dentro de um comentário denuncia o documento inteiro.
    for plain in (_plain(text), _plain(shown)):
        if MIXED_ALPHABET.search(plain):
            return "tem palavras com letras de outro alfabeto disfarçadas"
        if INSTRUCTION.search(plain):
            return "tem uma instrução dirigida ao assistente"
        if reason := _harvest(plain):
            return reason
    return None
