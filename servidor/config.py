"""Configuração só por variáveis de ambiente. Nenhum valor secreto fica no código nem é impresso.

Variáveis (todas opcionais para subir em modo local; o que faltar desliga só a parte que depende dela):
  PORT                     porta HTTP (o Railway define)
  SITE_URL                 endereço público do site, sem barra final (ex.: https://anubis.exemplo.app)
  DATA_DIR                 pasta do banco SQLite (no Railway: um volume)
  SEGREDO_SESSAO           segredo longo e aleatório que assina os cookies de sessão
  DISCORD_CLIENT_ID        aplicação do Discord usada no login (OAuth2)
  DISCORD_CLIENT_SECRET    segredo dessa aplicação
  DISCORD_BOT_TOKEN        token do bot Solaris (só no servidor): confere os cargos de quem entra no painel
  ANUBIS_GUILD_ID          id do servidor Anúbis
  PAINEL_CARGOS            nomes dos cargos que entram no painel, separados por vírgula (padrão: Anúbis, Administração, Staff | Header)
  KIZA_SEGREDO             segredo compartilhado com a Kiza (HMAC) para ela buscar as campanhas autorizadas
  DISCORD_API_BASE         só para testes (aponta para um Discord falso)
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _lista(valor: str) -> list[str]:
    return [p.strip() for p in valor.split(",") if p.strip()]


@dataclass
class Config:
    porta: int = 8000
    site_url: str = ""
    data_dir: Path = RAIZ / "dados"
    segredo_sessao: str = ""
    client_id: str = ""
    client_secret: str = ""
    bot_token: str = ""
    anubis_guild_id: str = ""
    painel_cargos: list[str] = field(default_factory=lambda: ["Anúbis", "Administração", "Staff | Header"])
    kiza_segredo: str = ""
    discord_api: str = "https://discord.com/api/v10"
    public: Path = RAIZ / "public"

    @property
    def login_ligado(self) -> bool:
        return bool(self.client_id and self.client_secret and self.bot_token and self.anubis_guild_id and self.site_url)

    @property
    def seguro(self) -> bool:
        return self.site_url.startswith("https://")


def carregar(env: dict | None = None) -> Config:
    e = os.environ if env is None else env
    c = Config()
    c.porta = int(e.get("PORT") or 8000)
    c.site_url = (e.get("SITE_URL") or "").strip().rstrip("/")
    if e.get("DATA_DIR"):
        c.data_dir = Path(e["DATA_DIR"])
    c.segredo_sessao = (e.get("SEGREDO_SESSAO") or "").strip() or secrets.token_hex(32)  # sem segredo fixo: sessões não sobrevivem a reinício
    c.client_id = (e.get("DISCORD_CLIENT_ID") or "").strip()
    c.client_secret = (e.get("DISCORD_CLIENT_SECRET") or "").strip()
    c.bot_token = (e.get("DISCORD_BOT_TOKEN") or "").strip()
    c.anubis_guild_id = (e.get("ANUBIS_GUILD_ID") or "").strip()
    if e.get("PAINEL_CARGOS"):
        c.painel_cargos = _lista(e["PAINEL_CARGOS"])
    c.kiza_segredo = (e.get("KIZA_SEGREDO") or "").strip()
    if e.get("DISCORD_API_BASE"):
        c.discord_api = e["DISCORD_API_BASE"].rstrip("/")
    return c
