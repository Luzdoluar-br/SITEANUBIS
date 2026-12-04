"""Cabeçalhos, limite de frequência, assinatura HMAC (Kiza ⇄ site) e validação de entradas. Tudo decidido no servidor."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
import unicodedata

from .banco import Banco, MODALIDADES, PROJETOS, agora

CABECALHOS = {
    "Content-Security-Policy": ("default-src 'self'; img-src 'self' data: https://cdn.discordapp.com; style-src 'self'; script-src 'self'; "
                                "font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; object-src 'none'; frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
}

RE_CONVITE = re.compile(r"^(?:https?://)?(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/([A-Za-z0-9-]{2,32})/?(?:[?#].*)?$")
RE_DISCORD_ID = re.compile(r"^\d{15,22}$")
TIPOS_COMUNIDADE = ("minecraft", "jogos", "anime", "arte", "estudos", "tecnologia", "social", "outro")


# ---------- assinatura da Kiza ----------
def assinar(segredo: str, metodo: str, caminho: str, ts: int, nonce: str, corpo: bytes) -> str:
    base = f"{metodo.upper()}\n{caminho}\n{ts}\n{nonce}\n".encode() + corpo
    return hmac.new(segredo.encode(), base, hashlib.sha256).hexdigest()


async def conferir_assinatura(banco: Banco, segredo: str, metodo: str, caminho: str, cab, corpo: bytes, janela: int = 120) -> str | None:
    """None se válida; senão o motivo (sem detalhes úteis a quem ataca). Nonce só vale uma vez."""
    if not segredo:
        return "desligado"
    try:
        ts = int(cab.get("X-Anubis-Ts", ""))
    except ValueError:
        return "assinatura"
    nonce, ass = cab.get("X-Anubis-Nonce", ""), cab.get("X-Anubis-Assinatura", "")
    if abs(agora() - ts) > janela or not re.fullmatch(r"[0-9a-f]{16,64}", nonce) or not ass:
        return "assinatura"
    if not hmac.compare_digest(assinar(segredo, metodo, caminho, ts, nonce, corpo), ass):
        return "assinatura"
    n = await banco.exec("INSERT OR IGNORE INTO usados (nonce, ts) VALUES (?, ?)", nonce, agora())
    if n == 0:
        return "repetida"
    await banco.exec("DELETE FROM usados WHERE ts < ?", agora() - 3600)
    return None


# ---------- limite de frequência (no banco: sobrevive a reinício e vale para várias instâncias) ----------
async def limitar(banco: Banco, chave: str, maximo: int, janela_s: int) -> bool:
    """True se pode seguir (e registra a tentativa); False se estourou."""
    corte = agora() - janela_s
    await banco.exec("DELETE FROM limites WHERE ts < ?", corte)
    r = await banco.um("SELECT COUNT(*) AS n FROM limites WHERE chave = ? AND ts >= ?", chave, corte)
    if r["n"] >= maximo:
        return False
    await banco.exec("INSERT INTO limites (chave, ts) VALUES (?, ?)", chave, agora())
    return True


def hash_ip(ip: str, segredo: str) -> str:
    return hmac.new(segredo.encode(), ip.encode(), hashlib.sha256).hexdigest()[:24]


# ---------- texto ----------
def limpar(texto, maximo: int) -> str:
    t = unicodedata.normalize("NFC", str(texto or ""))
    t = "".join(c for c in t if c in "\n\t" or unicodedata.category(c)[0] != "C")
    return t.strip()[:maximo]


def normalizar_nome(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome.casefold())
    return re.sub(r"[^a-z0-9]+", "", "".join(c for c in s if not unicodedata.combining(c)))


def cargo_permitido(cargos, cfg) -> bool:
    """O cargo vale pelo nome sem emoji, acento, espaço ou símbolo ('🧠 Administração' = 'Administração')."""
    aceitos = {normalizar_nome(c) for c in cfg.painel_cargos}
    return any(normalizar_nome(c) in aceitos for c in cargos)


def codigo_convite(link: str) -> str | None:
    m = RE_CONVITE.match(link.strip())
    return m.group(1) if m else None


def validar_solicitacao(dados: dict) -> tuple[dict | None, dict[str, str]]:
    """Valida e normaliza. Devolve (campos_limpos, erros_por_campo). Mensagens pensadas para quem preenche."""
    erros: dict[str, str] = {}
    nome = limpar(dados.get("nome_servidor"), 80)
    if len(nome) < 2:
        erros["nome_servidor"] = "Informe o nome do servidor (mínimo de 2 caracteres)."
    convite = limpar(dados.get("convite"), 200)
    codigo = codigo_convite(convite) if convite else None
    if not codigo:
        erros["convite"] = "Use um convite do Discord, como discord.gg/seucodigo. Prefira um convite que não expire."
    resp = limpar(dados.get("responsavel"), 80)
    if len(resp) < 2:
        erros["responsavel"] = "Informe o nome de quem responde pelo servidor."
    discord_ident = limpar(dados.get("discord"), 64)
    if len(discord_ident) < 2:
        erros["discord"] = "Informe seu usuário do Discord (ex.: nome ou nome#0000) ou o seu ID."
    descricao = limpar(dados.get("descricao"), 1200)
    if len(descricao) < 30:
        erros["descricao"] = "Descreva o servidor em pelo menos 30 caracteres: tema, tamanho e o que acontece nele."
    tipo = limpar(dados.get("tipo_comunidade"), 20).lower()
    if tipo not in TIPOS_COMUNIDADE:
        erros["tipo_comunidade"] = "Escolha o tipo de comunidade."
    modalidade = limpar(dados.get("modalidade"), 10).lower()
    if modalidade not in MODALIDADES:
        erros["modalidade"] = "Escolha a modalidade: parceria normal ou mega parceria."
    projetos = dados.get("projetos")
    projetos = [p for p in dict.fromkeys(projetos if isinstance(projetos, list) else []) if p in PROJETOS]
    if not projetos:
        erros["projetos"] = "Selecione ao menos um projeto para divulgar."
    motivo = limpar(dados.get("motivo"), 1200)
    if len(motivo) < 20:
        erros["motivo"] = "Conte por que quer essa parceria (pelo menos 20 caracteres)."
    if dados.get("concordo") is not True:
        erros["concordo"] = "É preciso concordar com os requisitos para enviar."
    if erros:
        return None, erros
    return {"nome_servidor": nome, "convite": convite, "codigo_convite": codigo, "responsavel": resp, "discord": discord_ident, "descricao": descricao,
            "tipo_comunidade": tipo, "modalidade": modalidade, "projetos": projetos, "motivo": motivo,
            "extra": limpar(dados.get("extra"), 1200)}, {}


def novo_token(n: int = 24) -> str:
    return secrets.token_urlsafe(n)


def tempo_igual(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
