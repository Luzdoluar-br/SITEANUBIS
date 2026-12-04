"""Aplicação web da ANÚBIS (aiohttp): páginas estáticas, API pública de parcerias, login Discord, API do painel e API da Kiza.

Regras de segurança (todas no servidor):
- Painel: sessão em cookie HttpOnly + cargos conferidos no Discord pelo bot; toda rota /api/admin exige sessão válida, cargo permitido e token CSRF.
- Formulário público: confere a origem, limita por IP (no banco), honeypot e validação completa antes de gravar.
- Kiza: cada chamada assinada com HMAC (método, caminho, horário, nonce de uso único, corpo).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from urllib.parse import urlparse

from aiohttp import web

from . import parcerias as P
from .banco import Banco, PROJETOS, agora
from .config import Config, carregar
from .discord import Discord
from .projetos import PERFIS, perfil_publico
from .seguranca import (CABECALHOS, conferir_assinatura, hash_ip, limitar, limpar, novo_token, tempo_igual, validar_solicitacao)

log = logging.getLogger("anubis.site")
TIPOS = {".woff2": "font/woff2", ".svg": "image/svg+xml", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".webp": "image/webp"}
COOKIE = "anubis_sessao"
ESTADO = "anubis_estado"
SESSAO_S = 8 * 3600


def resposta(dados, status: int = 200) -> web.Response:
    return web.json_response(dados, status=status, dumps=lambda o: json.dumps(o, ensure_ascii=False))


def erro(msg: str, status: int = 400, **extra) -> web.Response:
    return resposta({"erro": msg, **extra}, status)


def ip_do_pedido(req: web.Request) -> str:
    xff = req.headers.get("X-Forwarded-For", "")
    return (xff.split(",")[-1].strip() if xff else (req.remote or "0.0.0.0"))


def origem_ok(req: web.Request, cfg: Config) -> bool:
    """Pedidos que alteram dados só valem se vierem do próprio site (Origin ou Referer)."""
    o = req.headers.get("Origin") or req.headers.get("Referer") or ""
    if not o:
        return False
    host = urlparse(o).netloc.lower()
    permitidos = {req.host.lower()}
    if cfg.site_url:
        permitidos.add(urlparse(cfg.site_url).netloc.lower())
    return host in permitidos


@web.middleware
async def seguranca_mw(req: web.Request, handler):
    try:
        resp = await handler(req)
    except web.HTTPException as e:  # redirecionamentos e 401/403: mantém cookies e só acrescenta os cabeçalhos de segurança
        for k, v in CABECALHOS.items():
            e.headers.setdefault(k, v)
        e.headers["Cache-Control"] = "no-store"
        raise
    except P.Recusa as e:
        resp = erro(str(e), e.codigo)
    except Exception:  # noqa: BLE001
        log.exception("erro não tratado em %s %s", req.method, req.path)
        resp = erro("Algo deu errado do nosso lado. Tente novamente em instantes.", 500)
    for k, v in CABECALHOS.items():
        resp.headers.setdefault(k, v)
    if req.path.startswith("/api/") or req.path.startswith("/auth/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


# ---------------- sessão ----------------
async def sessao_atual(req: web.Request) -> dict | None:
    sid = req.cookies.get(COOKIE)
    if not sid:
        return None
    s = await req.app["banco"].um("SELECT * FROM sessoes WHERE id=? AND expira_em > ?", sid, agora())
    return s


async def exigir_painel(req: web.Request) -> dict:
    """Sessão válida + cargo permitido (conferido de novo a cada pedido de escrita por segurança) + CSRF nas escritas."""
    s = await sessao_atual(req)
    if not s:
        raise web.HTTPUnauthorized(text=json.dumps({"erro": "Entre com o Discord para acessar o painel."}), content_type="application/json")
    cfg: Config = req.app["cfg"]
    if not set(s["cargos"].split("|")) & set(cfg.painel_cargos):
        raise web.HTTPForbidden(text=json.dumps({"erro": "Seu cargo não dá acesso a esta área."}), content_type="application/json")
    if req.method not in ("GET", "HEAD"):
        if not origem_ok(req, cfg) or not tempo_igual(req.headers.get("X-CSRF", ""), s["csrf"]):
            raise web.HTTPForbidden(text=json.dumps({"erro": "Pedido recusado (verificação de segurança). Recarregue a página."}), content_type="application/json")
    return s


async def corpo_json(req: web.Request, limite: int = 20000) -> dict:
    if (req.content_length or 0) > limite:
        raise P.Recusa("Pedido grande demais.", 413)
    try:
        d = json.loads((await req.read())[:limite] or b"{}")
    except ValueError:
        raise P.Recusa("O pedido não está em JSON válido.")
    if not isinstance(d, dict):
        raise P.Recusa("Formato inesperado.")
    return d


# ---------------- login ----------------
async def entrar(req: web.Request) -> web.Response:
    cfg: Config = req.app["cfg"]
    if not cfg.login_ligado:
        return erro("O login pelo Discord ainda não foi configurado neste ambiente.", 503)
    estado = novo_token()
    r = web.HTTPFound(req.app["discord"].url_login(estado))
    r.set_cookie(ESTADO, estado, max_age=600, httponly=True, samesite="Lax", secure=cfg.seguro, path="/auth")
    raise r


async def retorno(req: web.Request) -> web.Response:
    cfg: Config = req.app["cfg"]
    d: Discord = req.app["discord"]
    estado, codigo = req.query.get("state", ""), req.query.get("code", "")
    if not cfg.login_ligado or not codigo or not tempo_igual(estado, req.cookies.get(ESTADO, "-")):
        raise web.HTTPFound("/painel/?erro=login")
    if not await limitar(req.app["banco"], "login:" + hash_ip(ip_do_pedido(req), cfg.segredo_sessao), 20, 600):
        raise web.HTTPFound("/painel/?erro=muitas")
    token = await d.trocar_codigo(codigo)
    eu = await d.quem_sou(token) if token else None
    if not eu:
        raise web.HTTPFound("/painel/?erro=login")
    cargos = await d.cargos_do_membro(str(eu["id"]))
    if not cargos or not set(cargos) & set(cfg.painel_cargos):
        await P.registrar(req.app["banco"], eu["id"], eu.get("global_name") or eu.get("username", "?"), "login_negado", "sessao", "-")
        raise web.HTTPFound("/painel/?erro=sem_acesso")
    sid, csrf = novo_token(32), novo_token()
    nome = eu.get("global_name") or eu.get("username", "?")
    await req.app["banco"].exec("INSERT INTO sessoes (id, discord_id, nome, avatar, cargos, csrf, criada_em, expira_em) VALUES (?,?,?,?,?,?,?,?)",
                                sid, str(eu["id"]), nome[:80], eu.get("avatar") or "", "|".join(cargos), csrf, agora(), agora() + SESSAO_S)
    await P.registrar(req.app["banco"], eu["id"], nome, "login", "sessao", "-")
    r = web.HTTPFound("/painel/")
    r.set_cookie(COOKIE, sid, max_age=SESSAO_S, httponly=True, samesite="Lax", secure=cfg.seguro, path="/")
    r.del_cookie(ESTADO, path="/auth")
    raise r


async def sair(req: web.Request) -> web.Response:
    s = await sessao_atual(req)
    if s and origem_ok(req, req.app["cfg"]):
        await req.app["banco"].exec("DELETE FROM sessoes WHERE id=?", s["id"])
    r = resposta({"ok": True})
    r.del_cookie(COOKIE, path="/")
    return r


async def eu(req: web.Request) -> web.Response:
    cfg: Config = req.app["cfg"]
    s = await sessao_atual(req)
    base = {"login_ligado": cfg.login_ligado}
    if not s:
        return resposta({**base, "logado": False})
    permitido = bool(set(s["cargos"].split("|")) & set(cfg.painel_cargos))
    return resposta({**base, "logado": True, "permitido": permitido, "nome": s["nome"], "csrf": s["csrf"] if permitido else "", "cargos": s["cargos"].split("|")})


# ---------------- público ----------------
async def projetos_publicos(req: web.Request) -> web.Response:
    return resposta({"projetos": [perfil_publico(p) for p in PERFIS]})


async def parceiros_publicos(req: web.Request) -> web.Response:
    return resposta({"parceiros": await P.publicos(req.app["banco"])})


async def solicitar(req: web.Request) -> web.Response:
    cfg: Config = req.app["cfg"]
    banco: Banco = req.app["banco"]
    if not origem_ok(req, cfg):
        return erro("Pedido recusado. Envie o formulário pela página de parcerias.", 403)
    dados = await corpo_json(req)
    if dados.get("site_web"):  # honeypot: campo escondido que pessoas não preenchem
        return resposta({"ok": True, "protocolo": "000000"})
    ih = hash_ip(ip_do_pedido(req), cfg.segredo_sessao)
    if not await limitar(banco, "solicitar:" + ih, 5, 3600):
        return erro("Você enviou solicitações demais em pouco tempo. Tente novamente mais tarde.", 429)
    campos, erros = validar_solicitacao(dados)
    if erros:
        return erro("Revise os campos destacados.", 422, campos=erros)
    guild = await req.app["discord"].resolver_convite(campos["codigo_convite"])
    if guild is None:
        # convite inválido/expirado: não aceitamos, para não encher o painel de lixo; o aviso explica o que fazer
        # (se a API estiver fora do ar o resultado é o mesmo: pedimos para tentar de novo)
        return erro("Não conseguimos confirmar esse convite no Discord. Crie um convite que não expire e tente de novo.", 422, campos={"convite": "Convite não confirmado."})
    r = await P.registrar_solicitacao(banco, campos, guild, ih, "")
    await P.registrar(banco, "publico", "Formulário", "nova_solicitacao", "solicitacao", r["solicitacao_id"], f"{campos['modalidade']}:{','.join(campos['projetos'])}")
    return resposta({"ok": True, "protocolo": f"{r['solicitacao_id']:06d}"}, 201)


# ---------------- painel ----------------
def _int(req: web.Request, nome: str) -> int:
    try:
        return int(req.match_info[nome])
    except ValueError:
        raise P.Recusa("Identificador inválido.", 404)


async def a_resumo(req):
    await exigir_painel(req)
    return resposta(await P.resumo(req.app["banco"]))


async def a_solicitacoes(req):
    await exigir_painel(req)
    q = req.query
    return resposta({"solicitacoes": await P.listar_solicitacoes(req.app["banco"], q.get("q", ""), q.get("projeto", ""), q.get("modalidade", ""), q.get("status", ""))})


async def a_solicitacao(req):
    await exigir_painel(req)
    return resposta(await P.detalhe_solicitacao(req.app["banco"], _int(req, "id")))


async def a_decisao(req):
    s = await exigir_painel(req)
    d = await corpo_json(req)
    return resposta(await P.decidir(req.app["banco"], _int(req, "id"), str(d.get("acao", "")), s["discord_id"], s["nome"], str(d.get("observacao", ""))))


async def a_observacao(req):
    s = await exigir_painel(req)
    d = await corpo_json(req)
    await P.observar(req.app["banco"], _int(req, "id"), s["discord_id"], s["nome"], str(d.get("texto", "")))
    return resposta({"ok": True})


async def a_parceiros(req):
    await exigir_painel(req)
    q = req.query
    return resposta({"parceiros": await P.listar_parceiros(req.app["banco"], q.get("q", ""), q.get("situacao", ""), q.get("projeto", ""))})


async def a_parceiro(req):
    await exigir_painel(req)
    return resposta(await P.detalhe_parceiro(req.app["banco"], _int(req, "id")))


async def a_editar_parceiro(req):
    s = await exigir_painel(req)
    return resposta(await P.editar_parceiro(req.app["banco"], _int(req, "id"), s["discord_id"], s["nome"], await corpo_json(req)))


async def a_campanhas(req):
    await exigir_painel(req)
    return resposta({"campanhas": await P.listar_campanhas(req.app["banco"], req.query.get("status", ""), req.query.get("projeto", ""))})


async def a_criar_campanha(req):
    s = await exigir_painel(req)
    return resposta(await P.criar_campanha(req.app["banco"], s["discord_id"], s["nome"], await corpo_json(req)), 201)


async def a_previa(req):
    await exigir_painel(req)
    return resposta(await P.previa(req.app["banco"], _int(req, "id")))


async def a_autorizar(req):
    s = await exigir_painel(req)
    await P.autorizar_campanha(req.app["banco"], _int(req, "id"), s["discord_id"], s["nome"])
    return resposta({"ok": True})


async def a_cancelar(req):
    s = await exigir_painel(req)
    await P.cancelar_campanha(req.app["banco"], _int(req, "id"), s["discord_id"], s["nome"])
    return resposta({"ok": True})


async def a_auditoria(req):
    await exigir_painel(req)
    return resposta({"registros": await P.auditoria(req.app["banco"], req.query.get("acao", ""))})


# ---------------- Kiza ----------------
async def _kiza(req: web.Request) -> bytes:
    cfg: Config = req.app["cfg"]
    corpo = await req.read()
    motivo = await conferir_assinatura(req.app["banco"], cfg.kiza_segredo, req.method, req.path, req.headers, corpo)
    if motivo == "desligado":
        raise web.HTTPServiceUnavailable(text=json.dumps({"erro": "integração desligada"}), content_type="application/json")
    if motivo:
        raise web.HTTPUnauthorized(text=json.dumps({"erro": "assinatura inválida"}), content_type="application/json")
    return corpo


async def k_pendentes(req):
    await _kiza(req)
    return resposta({"campanhas": await P.pendentes_para_kiza(req.app["banco"])})


async def k_resultado(req):
    corpo = await _kiza(req)
    try:
        d = json.loads(corpo or b"{}")
    except ValueError:
        return erro("JSON inválido")
    return resposta(await P.resultado_da_kiza(req.app["banco"], _int(req, "id"), d.get("ok") is True, str(d.get("detalhe", ""))))


async def k_sincronizar(req):
    corpo = await _kiza(req)
    try:
        d = json.loads(corpo or b"{}")
    except ValueError:
        return erro("JSON inválido")
    itens = d.get("parcerias") if isinstance(d.get("parcerias"), list) else []
    return resposta(await P.importar_da_kiza(req.app["banco"], itens))


# ---------------- páginas ----------------
async def pagina(req: web.Request) -> web.StreamResponse:
    pub: Path = req.app["cfg"].public
    rel = req.match_info.get("ruta", "")
    alvo = (pub / rel).resolve()
    if pub.resolve() not in alvo.parents and alvo != pub.resolve():
        raise web.HTTPNotFound()
    if alvo.is_dir():
        alvo = alvo / "index.html"
    if not alvo.is_file():
        r = web.FileResponse(pub / "404.html", status=404) if (pub / "404.html").is_file() else web.Response(status=404, text="Não encontrado")
        return r
    r = web.FileResponse(alvo)
    if alvo.suffix in TIPOS:
        r.content_type = TIPOS[alvo.suffix]
    r.headers["Cache-Control"] = "public, max-age=86400" if alvo.suffix in (".woff2", ".svg", ".png", ".webp", ".jpg") else "no-cache"
    return r


async def saude(req):
    return web.Response(text="ok")


def criar_app(cfg: Config | None = None, discord: Discord | None = None, banco: Banco | None = None) -> web.Application:
    cfg = cfg or carregar()
    app = web.Application(middlewares=[seguranca_mw], client_max_size=64 * 1024)
    app["cfg"], app["discord"] = cfg, discord or Discord(cfg)
    app["banco"] = banco or Banco(cfg.data_dir / "site.db")
    r = app.router
    r.add_get("/saude", saude)
    r.add_get("/auth/entrar", entrar)
    r.add_get("/auth/retorno", retorno)
    r.add_post("/auth/sair", sair)
    r.add_get("/api/eu", eu)
    r.add_get("/api/publico/projetos", projetos_publicos)
    r.add_get("/api/publico/parceiros", parceiros_publicos)
    r.add_post("/api/parcerias/solicitar", solicitar)
    a = "/api/admin"
    r.add_get(f"{a}/resumo", a_resumo)
    r.add_get(f"{a}/solicitacoes", a_solicitacoes)
    r.add_get(f"{a}/solicitacoes/{{id}}", a_solicitacao)
    r.add_post(f"{a}/solicitacoes/{{id}}/decisao", a_decisao)
    r.add_post(f"{a}/solicitacoes/{{id}}/observacao", a_observacao)
    r.add_get(f"{a}/parceiros", a_parceiros)
    r.add_get(f"{a}/parceiros/{{id}}", a_parceiro)
    r.add_post(f"{a}/parceiros/{{id}}", a_editar_parceiro)
    r.add_get(f"{a}/campanhas", a_campanhas)
    r.add_post(f"{a}/campanhas", a_criar_campanha)
    r.add_get(f"{a}/campanhas/{{id}}/previa", a_previa)
    r.add_post(f"{a}/campanhas/{{id}}/autorizar", a_autorizar)
    r.add_post(f"{a}/campanhas/{{id}}/cancelar", a_cancelar)
    r.add_get(f"{a}/auditoria", a_auditoria)
    r.add_get("/api/bot/campanhas/pendentes", k_pendentes)
    r.add_post("/api/bot/campanhas/{id}/resultado", k_resultado)
    r.add_post("/api/bot/parcerias/sincronizar", k_sincronizar)
    r.add_get("/{ruta:.*}", pagina)
    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    cfg = carregar()
    if not cfg.login_ligado:
        log.warning("Login do painel desligado: faltam variáveis (veja servidor/config.py)")
    if not cfg.kiza_segredo:
        log.warning("Integração com a Kiza desligada: falta KIZA_SEGREDO")
    web.run_app(criar_app(cfg), port=cfg.porta, print=None)


if __name__ == "__main__":
    main()
