"""Cliente mínimo da API do Discord (aiohttp): login OAuth2, cargos de quem entra no painel e resolução de convite.
O token do bot só existe aqui, no servidor. Falha de rede nunca derruba o site: devolve None e quem chamou decide."""
from __future__ import annotations

import logging
from urllib.parse import urlencode

import aiohttp

from .config import Config

log = logging.getLogger("anubis.site.discord")
ESCOPO = "identify"
TEMPO = aiohttp.ClientTimeout(total=8)


class Discord:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def url_login(self, estado: str) -> str:
        q = urlencode({"client_id": self.cfg.client_id, "redirect_uri": f"{self.cfg.site_url}/auth/retorno", "response_type": "code",
                       "scope": ESCOPO, "state": estado, "prompt": "none"})
        return f"https://discord.com/oauth2/authorize?{q}"

    async def _json(self, sessao: aiohttp.ClientSession, metodo: str, url: str, **kw):
        try:
            async with sessao.request(metodo, url, timeout=TEMPO, **kw) as r:
                if r.status >= 400:
                    log.info("Discord %s %s -> HTTP %s", metodo, url.split("?")[0].replace(self.cfg.discord_api, ""), r.status)
                    return None
                return await r.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            log.info("Discord falhou (%s)", type(e).__name__)
            return None

    async def trocar_codigo(self, codigo: str) -> str | None:
        async with aiohttp.ClientSession() as s:
            dados = await self._json(s, "POST", f"{self.cfg.discord_api}/oauth2/token", data={
                "client_id": self.cfg.client_id, "client_secret": self.cfg.client_secret, "grant_type": "authorization_code",
                "code": codigo, "redirect_uri": f"{self.cfg.site_url}/auth/retorno"})
            return (dados or {}).get("access_token")

    async def quem_sou(self, access_token: str) -> dict | None:
        async with aiohttp.ClientSession() as s:
            return await self._json(s, "GET", f"{self.cfg.discord_api}/users/@me", headers={"Authorization": f"Bearer {access_token}"})

    async def cargos_do_membro(self, discord_id: str) -> list[str] | None:
        """Nomes dos cargos do membro NA ANÚBIS (consulta feita pelo bot). None = não é membro ou falhou (nega acesso)."""
        cab = {"Authorization": f"Bot {self.cfg.bot_token}"}
        async with aiohttp.ClientSession(headers=cab) as s:
            membro = await self._json(s, "GET", f"{self.cfg.discord_api}/guilds/{self.cfg.anubis_guild_id}/members/{discord_id}")
            roles = await self._json(s, "GET", f"{self.cfg.discord_api}/guilds/{self.cfg.anubis_guild_id}/roles")
        if not membro or roles is None:
            return None
        por_id = {r["id"]: r["name"] for r in roles}
        return [por_id[i] for i in membro.get("roles", []) if i in por_id]

    async def resolver_convite(self, codigo: str) -> dict | None:
        """Descobre o servidor de um convite (público, sem token). Serve para não duplicar parceiros."""
        async with aiohttp.ClientSession() as s:
            d = await self._json(s, "GET", f"{self.cfg.discord_api}/invites/{codigo}?with_counts=true")
        if not d or not d.get("guild"):
            return None
        g = d["guild"]
        return {"guild_id": str(g["id"]), "nome": g.get("name", ""), "membros": d.get("approximate_member_count")}
