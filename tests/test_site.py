"""Testes do site: formulário, deduplicação, painel (login, cargos, CSRF), campanhas, API assinada da Kiza e páginas.
Servidor real do aiohttp em memória; só o Discord é substituído por um falso (o que a rede traria, com respostas controladas)."""
import asyncio
import json
import secrets
import sys
import time
from pathlib import Path

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from servidor import parcerias as P  # noqa: E402
from servidor.app import COOKIE, ESTADO, criar_app  # noqa: E402
from servidor.banco import Banco  # noqa: E402
from servidor.config import Config  # noqa: E402
from servidor.seguranca import assinar, codigo_convite, validar_solicitacao  # noqa: E402

SEGREDO_KIZA = "segredo-de-teste-da-kiza"


class DiscordFalso:
    """Mesma interface do cliente real. Convites: 'vulpusfan'/'vulpusfan2' -> mesmo servidor 111; 'outro' -> 222; 'morto' -> inválido."""

    def __init__(self):
        self.convites = {"vulpusfan": {"guild_id": "111111111111111111", "nome": "Fãs da Vulpus", "membros": 50},
                         "vulpusfan2": {"guild_id": "111111111111111111", "nome": "Fãs da Vulpus", "membros": 50},
                         "outro": {"guild_id": "222222222222222222", "nome": "Outro Servidor", "membros": 10}}
        self.cargos = {"900": ["Administração"], "901": ["Helper"], "902": []}

    def url_login(self, estado): return f"https://discord.test/auth?state={estado}"
    async def trocar_codigo(self, codigo): return {"adm": "t900", "helper": "t901", "ninguem": "t902", "ruim": None}[codigo]
    async def quem_sou(self, token): return {"id": token[1:], "username": "user" + token[1:], "global_name": "Pessoa " + token[1:]}
    async def cargos_do_membro(self, did): return self.cargos.get(did)
    async def resolver_convite(self, codigo): return self.convites.get(codigo)


def cfg_teste() -> Config:
    c = Config()
    c.site_url, c.segredo_sessao, c.kiza_segredo = "http://127.0.0.1", "s" * 32, SEGREDO_KIZA
    c.client_id, c.client_secret, c.bot_token, c.anubis_guild_id = "1", "2", "3", "4"
    return c


FORM = {"nome_servidor": "Fãs da Vulpus", "convite": "https://discord.gg/vulpusfan", "responsavel": "Ana", "discord": "ana#0001",
        "descricao": "Servidor de fãs de Minecraft com eventos semanais e uns cinquenta membros ativos.", "tipo_comunidade": "minecraft",
        "modalidade": "mega", "projetos": ["vulpus"], "motivo": "Queremos trocar divulgação com uma comunidade parecida.", "concordo": True}


def rodar(corpo):
    """corpo(cliente, banco, discord) -> coroutine; abre servidor, executa e fecha."""
    async def principal():
        banco, dc = Banco(":memory:"), DiscordFalso()
        app = criar_app(cfg_teste(), dc, banco)
        async with TestClient(TestServer(app)) as cli:
            await corpo(cli, banco, dc)
        banco.fechar()
    asyncio.run(principal())


def hdr(cli, extra=None):
    h = {"Origin": str(cli.make_url("/")).rstrip("/")}
    h.update(extra or {})
    return h


async def entrar_como(cli, quem):
    await cli.get("/auth/entrar", allow_redirects=False)
    estado = cli.session.cookie_jar.filter_cookies(cli.make_url("/"))[ESTADO].value if False else None
    r = await cli.get("/auth/entrar", allow_redirects=False)
    estado = r.headers["Location"].split("state=")[1]
    r = await cli.get(f"/auth/retorno?code={quem}&state={estado}", allow_redirects=False)
    return r.headers.get("Location", "")


async def painel_csrf(cli):
    eu = await (await cli.get("/api/eu")).json()
    return eu["csrf"]


async def post(cli, url, dados, csrf=None):
    h = hdr(cli, {"X-CSRF": csrf} if csrf else None)
    return await cli.post(url, json=dados, headers=h)


# ---------------- validação ----------------
def test_validacao_aceita_formulario_bom_e_explica_erros():
    ok, erros = validar_solicitacao(FORM)
    assert not erros and ok["codigo_convite"] == "vulpusfan" and ok["projetos"] == ["vulpus"]
    ruim, erros = validar_solicitacao({"nome_servidor": "x", "convite": "http://golpe.com/abc", "projetos": ["nada"], "modalidade": "x"})
    assert ruim is None
    for campo in ("nome_servidor", "convite", "responsavel", "discord", "descricao", "tipo_comunidade", "modalidade", "projetos", "motivo", "concordo"):
        assert campo in erros and erros[campo]
    assert codigo_convite("discord.com/invite/abc-123") == "abc-123" and codigo_convite("https://exemplo.com/discord.gg/abc") is None


def test_varios_projetos_e_sem_duplicados():
    ok, _ = validar_solicitacao({**FORM, "projetos": ["vulpus", "sonhe", "vulpus", "invalido"]})
    assert ok["projetos"] == ["vulpus", "sonhe"]


# ---------------- formulário público ----------------
def test_formulario_confere_origem_honeypot_e_limite():
    async def c(cli, banco, dc):
        r = await cli.post("/api/parcerias/solicitar", json=FORM)  # sem Origin
        assert r.status == 403
        r = await cli.post("/api/parcerias/solicitar", json={**FORM, "site_web": "robo"}, headers=hdr(cli))
        assert r.status == 200 and (await banco.um("SELECT COUNT(*) n FROM solicitacoes"))["n"] == 0  # fingiu aceitar, nada gravado
        r = await cli.post("/api/parcerias/solicitar", json={**FORM, "descricao": "curta"}, headers=hdr(cli))
        j = await r.json()
        assert r.status == 422 and "descricao" in j["campos"]
        r = await cli.post("/api/parcerias/solicitar", json={**FORM, "convite": "discord.gg/morto"}, headers=hdr(cli))
        assert r.status == 422 and "convite" in (await r.json())["campos"]
        # 5 por hora por IP: as tentativas acima já contaram; as seguintes estouram
        codigos = [(await cli.post("/api/parcerias/solicitar", json=FORM, headers=hdr(cli))).status for _ in range(4)]
        assert 429 in codigos
    rodar(c)


def test_mesmo_servidor_para_dois_projetos_nao_duplica_parceiro():
    async def c(cli, banco, dc):
        r = await cli.post("/api/parcerias/solicitar", json=FORM, headers=hdr(cli))
        assert r.status == 201
        # outro convite do MESMO servidor, agora para o SONHE: reaproveita o parceiro
        r = await cli.post("/api/parcerias/solicitar", json={**FORM, "convite": "discord.gg/vulpusfan2", "projetos": ["sonhe"], "modalidade": "normal"}, headers=hdr(cli))
        assert r.status == 201
        assert (await banco.um("SELECT COUNT(*) n FROM parceiros"))["n"] == 1
        assert (await banco.um("SELECT COUNT(*) n FROM solicitacoes"))["n"] == 2
        # repetir a mesma coisa enquanto está em análise: recusa
        r = await cli.post("/api/parcerias/solicitar", json=FORM, headers=hdr(cli))
        assert r.status == 409
    rodar(c)


def test_parceiro_novo_nao_aparece_ativo_antes_da_aprovacao():
    async def c(cli, banco, dc):
        await cli.post("/api/parcerias/solicitar", json=FORM, headers=hdr(cli))
        assert (await banco.um("SELECT situacao FROM parceiros"))["situacao"] == "suspenso"
        assert (await (await cli.get("/api/publico/parceiros")).json())["parceiros"] == []
    rodar(c)


# ---------------- painel: acesso ----------------
def test_painel_exige_login_cargo_e_csrf():
    async def c(cli, banco, dc):
        assert (await cli.get("/api/admin/resumo")).status == 401
        assert "erro=sem_acesso" in await entrar_como(cli, "ninguem")      # sem cargo nenhum
        assert (await cli.get("/api/admin/resumo")).status == 401
        assert "erro=sem_acesso" in await entrar_como(cli, "helper")       # cargo existe mas não é do painel
        assert (await cli.get("/api/admin/resumo")).status == 401
        assert "erro=login" in await entrar_como(cli, "ruim")              # Discord recusou o código
        assert (await cli.get("/auth/retorno?code=adm&state=forjado", allow_redirects=False)).headers["Location"].endswith("erro=login")
        assert (await entrar_como(cli, "adm")).endswith("/painel/")
        assert (await cli.get("/api/admin/resumo")).status == 200
        csrf = await painel_csrf(cli)
        r = await cli.post("/api/admin/solicitacoes/1/decisao", json={"acao": "aprovar"}, headers=hdr(cli))  # sem CSRF
        assert r.status == 403
        r = await cli.post("/api/admin/solicitacoes/1/decisao", json={"acao": "aprovar"}, headers={"X-CSRF": csrf, "Origin": "http://evil.example"})
        assert r.status == 403
        logs = [l["acao"] for l in await P.auditoria(banco)]
        assert logs.count("login_negado") == 2 and "login" in logs
    rodar(c)


# ---------------- painel: fluxo completo ----------------
async def solicitar_e_logar(cli, banco):
    r = await cli.post("/api/parcerias/solicitar", json=FORM, headers=hdr(cli))
    assert r.status == 201
    await entrar_como(cli, "adm")
    return await painel_csrf(cli)


def test_aprovar_rejeitar_pedir_info_e_observacao():
    async def c(cli, banco, dc):
        csrf = await solicitar_e_logar(cli, banco)
        lista = (await (await cli.get("/api/admin/solicitacoes?projeto=vulpus&modalidade=mega&q=vulpus")).json())["solicitacoes"]
        assert len(lista) == 1 and lista[0]["projetos"] == ["vulpus"]
        assert (await (await cli.get("/api/admin/solicitacoes?projeto=sonhe")).json())["solicitacoes"] == []
        sid = lista[0]["id"]
        det = await (await cli.get(f"/api/admin/solicitacoes/{sid}")).json()
        assert "ip_hash" not in det and det["guild_id"] == "111111111111111111"
        r = await post(cli, f"/api/admin/solicitacoes/{sid}/decisao", {"acao": "rejeitar"}, csrf)
        assert r.status == 400  # exige motivo
        assert (await post(cli, f"/api/admin/solicitacoes/{sid}/decisao", {"acao": "pedir_info", "observacao": "Qual o tamanho real do servidor?"}, csrf)).status == 200
        assert (await post(cli, f"/api/admin/solicitacoes/{sid}/observacao", {"texto": "Aguardando resposta da Ana."}, csrf)).status == 200
        assert (await post(cli, f"/api/admin/solicitacoes/{sid}/decisao", {"acao": "aprovar", "observacao": "Tudo certo"}, csrf)).status == 200
        assert (await post(cli, f"/api/admin/solicitacoes/{sid}/decisao", {"acao": "rejeitar", "observacao": "mudei de ideia"}, csrf)).status == 409  # já decidida
        resumo = await (await cli.get("/api/admin/resumo")).json()
        assert resumo["ativos"] == 1 and resumo["aprovadas"] == 1 and resumo["pendentes"] == 0 and resumo["por_projeto"]["vulpus"] == 1
        det = await (await cli.get(f"/api/admin/solicitacoes/{sid}")).json()
        assert len(det["observacoes"]) == 3 and det["status"] == "aprovada"
        acoes = [l["acao"] for l in (await (await cli.get("/api/admin/auditoria")).json())["registros"]]
        assert {"pedir_informacao", "aprovar_solicitacao", "observacao", "nova_solicitacao"} <= set(acoes)
        # rejeição de outra solicitação (outro servidor)
        await cli.post("/api/parcerias/solicitar", json={**FORM, "convite": "discord.gg/outro", "nome_servidor": "Outro"}, headers=hdr(cli))
        lista = (await (await cli.get("/api/admin/solicitacoes?status=pendente")).json())["solicitacoes"]
        assert (await post(cli, f"/api/admin/solicitacoes/{lista[0]['id']}/decisao", {"acao": "rejeitar", "observacao": "Fora do perfil da rede"}, csrf)).status == 200
        assert (await (await cli.get("/api/admin/resumo")).json())["rejeitadas"] == 1
    rodar(c)


def test_parceiro_edicao_e_vitrine_publica():
    async def c(cli, banco, dc):
        csrf = await solicitar_e_logar(cli, banco)
        sid = (await (await cli.get("/api/admin/solicitacoes")).json())["solicitacoes"][0]["id"]
        await post(cli, f"/api/admin/solicitacoes/{sid}/decisao", {"acao": "aprovar"}, csrf)
        pid = (await (await cli.get("/api/admin/parceiros")).json())["parceiros"][0]["id"]
        assert (await (await cli.get("/api/publico/parceiros")).json())["parceiros"] == []  # ainda sem autorização de divulgar
        assert (await post(cli, f"/api/admin/parceiros/{pid}", {"divulgacao_publica": True, "responsavel_interno": "Kope"}, csrf)).status == 200
        pub = (await (await cli.get("/api/publico/parceiros")).json())["parceiros"]
        assert pub == [{"nome": "Fãs da Vulpus", "projetos": ["vulpus"], "destaque": False}]  # nada de convite/responsável/id
        assert (await post(cli, f"/api/admin/parceiros/{pid}", {"situacao": "suspenso"}, csrf)).status == 200
        assert (await (await cli.get("/api/publico/parceiros")).json())["parceiros"] == []
        assert (await post(cli, f"/api/admin/parceiros/{pid}", {"situacao": "inventada"}, csrf)).status == 400
        det = await (await cli.get(f"/api/admin/parceiros/{pid}")).json()
        assert det["vinculos"][0]["projeto"] == "vulpus" and det["responsavel_interno"] == "Kope"
        acoes = [l["acao"] for l in await P.auditoria(banco)]
        assert {"suspender", "alterar_responsavel", "divulgacao_publica_liga"} <= set(acoes)
    rodar(c)


# ---------------- campanhas + Kiza ----------------
CANAL = "333333333333333333"


async def preparar_parceiro_ativo(cli, banco):
    csrf = await solicitar_e_logar(cli, banco)
    sid = (await (await cli.get("/api/admin/solicitacoes")).json())["solicitacoes"][0]["id"]
    await post(cli, f"/api/admin/solicitacoes/{sid}/decisao", {"acao": "aprovar"}, csrf)
    pid = (await (await cli.get("/api/admin/parceiros")).json())["parceiros"][0]["id"]
    return csrf, pid


def req_kiza(cli, metodo, caminho, corpo=b"", segredo=SEGREDO_KIZA, ts=None, nonce=None):
    ts, nonce = ts or int(time.time()), nonce or secrets.token_hex(12)
    return dict(headers={"X-Anubis-Ts": str(ts), "X-Anubis-Nonce": nonce, "X-Anubis-Assinatura": assinar(segredo, metodo, caminho, ts, nonce, corpo)}, data=corpo)


def test_campanha_regras_previa_autorizacao_e_frequencia():
    async def c(cli, banco, dc):
        csrf, pid = await preparar_parceiro_ativo(cli, banco)
        base = {"parceiro_id": pid, "projeto": "vulpus", "modalidade": "mega", "mensagem_extra": "Feliz de chegar aí!", "mencao_mutua": True}
        assert (await post(cli, "/api/admin/campanhas", {**base, "projeto": "sonhe"}, csrf)).status == 409   # sem parceria aprovada com o SONHE
        assert (await post(cli, "/api/admin/campanhas", {**base, "projeto": "x"}, csrf)).status == 400
        r = await post(cli, "/api/admin/campanhas", base, csrf)
        assert r.status == 201
        cid = (await r.json())["id"]
        pv = await (await cli.get(f"/api/admin/campanhas/{cid}/previa")).json()
        m = pv["mensagem"]
        assert "VULPUS" in m["titulo"] and "SONHE" not in json.dumps(m) and "ANÚBIS" not in m["titulo"] and "Feliz de chegar aí!" in m["descricao"]
        assert any(n == "Parceria" for n, _ in m["campos"])
        # rascunho: a Kiza não enxerga
        k = req_kiza(cli, "GET", "/api/bot/campanhas/pendentes")
        assert (await (await cli.get("/api/bot/campanhas/pendentes", **k)).json())["campanhas"] == []
        assert (await post(cli, f"/api/admin/campanhas/{cid}/autorizar", {}, csrf)).status == 200
        assert (await post(cli, f"/api/admin/campanhas/{cid}/autorizar", {}, csrf)).status == 409   # não autoriza duas vezes
        # segunda campanha do mesmo projeto no mesmo parceiro em < 7 dias: bloqueada
        cid2 = (await (await post(cli, "/api/admin/campanhas", {**base, "modalidade": "mega"}, csrf)).json())["id"]
        assert (await post(cli, f"/api/admin/campanhas/{cid2}/autorizar", {}, csrf)).status == 409
        assert (await post(cli, f"/api/admin/campanhas/{cid2}/cancelar", {}, csrf)).status == 200
        pend = (await (await cli.get("/api/bot/campanhas/pendentes", **req_kiza(cli, "GET", "/api/bot/campanhas/pendentes"))).json())["campanhas"]
        assert len(pend) == 1 and pend[0]["id"] == cid and pend[0]["guild_id"] == "111111111111111111" and pend[0]["parceiro"] == "Fãs da Vulpus"
        # confirmação idempotente
        corpo = json.dumps({"ok": True, "detalhe": "mensagem 1"}).encode()
        r1 = await cli.post(f"/api/bot/campanhas/{cid}/resultado", **req_kiza(cli, "POST", f"/api/bot/campanhas/{cid}/resultado", corpo))
        r2 = await cli.post(f"/api/bot/campanhas/{cid}/resultado", **req_kiza(cli, "POST", f"/api/bot/campanhas/{cid}/resultado", corpo))
        assert (await r1.json())["atualizada"] is True and (await r2.json())["atualizada"] is False
        assert (await (await cli.get("/api/bot/campanhas/pendentes", **req_kiza(cli, "GET", "/api/bot/campanhas/pendentes"))).json())["campanhas"] == []
        resumo = await (await cli.get("/api/admin/resumo")).json()
        assert resumo["mega_realizadas"] == 1
        lista = (await (await cli.get("/api/admin/campanhas?status=enviada")).json())["campanhas"]
        assert lista[0]["parceiro"] == "Fãs da Vulpus" and lista[0]["projeto"] == "vulpus"
    rodar(c)


def test_mega_exige_parceria_mega_e_normal_usa_texto_padrao():
    async def c(cli, banco, dc):
        await cli.post("/api/parcerias/solicitar", json={**FORM, "modalidade": "normal", "projetos": ["sonhe"]}, headers=hdr(cli))
        await entrar_como(cli, "adm")
        csrf = await painel_csrf(cli)
        sid = (await (await cli.get("/api/admin/solicitacoes")).json())["solicitacoes"][0]["id"]
        await post(cli, f"/api/admin/solicitacoes/{sid}/decisao", {"acao": "aprovar"}, csrf)
        pid = (await (await cli.get("/api/admin/parceiros")).json())["parceiros"][0]["id"]
        base = {"parceiro_id": pid, "projeto": "sonhe"}
        assert (await post(cli, "/api/admin/campanhas", {**base, "modalidade": "mega"}, csrf)).status == 409
        cid = (await (await post(cli, "/api/admin/campanhas", {**base, "modalidade": "normal", "mensagem_extra": "ignorada"}, csrf)).json())["id"]
        m = (await (await cli.get(f"/api/admin/campanhas/{cid}/previa")).json())["mensagem"]
        assert "SONHE" in m["titulo"] and "ignorada" not in json.dumps(m) and "VULPUS" not in json.dumps(m) and "Kiza" not in m["descricao"]
    rodar(c)


def test_kiza_assinatura_nonce_e_horario():
    async def c(cli, banco, dc):
        caminho = "/api/bot/campanhas/pendentes"
        assert (await cli.get(caminho)).status == 401                                                       # sem assinatura
        assert (await cli.get(caminho, **req_kiza(cli, "GET", caminho, segredo="errado"))).status == 401     # segredo errado
        assert (await cli.get(caminho, **req_kiza(cli, "GET", caminho, ts=int(time.time()) - 600))).status == 401  # horário velho
        ok = req_kiza(cli, "GET", caminho)
        assert (await cli.get(caminho, **ok)).status == 200
        assert (await cli.get(caminho, **ok)).status == 401                                                 # repetição do mesmo nonce
        outro = req_kiza(cli, "GET", "/api/bot/campanhas/1/resultado")                                      # assinatura vale só para o caminho assinado
        assert (await cli.get(caminho, **outro)).status == 401
    rodar(c)


def test_kiza_desligada_sem_segredo():
    async def principal():
        c = cfg_teste(); c.kiza_segredo = ""
        banco = Banco(":memory:")
        async with TestClient(TestServer(criar_app(c, DiscordFalso(), banco))) as cli:
            assert (await cli.get("/api/bot/campanhas/pendentes", **req_kiza(cli, "GET", "/api/bot/campanhas/pendentes"))).status == 503
    asyncio.run(principal())


# ---------------- páginas ----------------
def test_paginas_cabecalhos_e_caminhos_perigosos(tmp_path):
    async def principal():
        (tmp_path / "index.html").write_text("<h1>oi</h1>", encoding="utf-8")
        (tmp_path / "404.html").write_text("<h1>nada</h1>", encoding="utf-8")
        (tmp_path / "sub").mkdir(); (tmp_path / "sub" / "index.html").write_text("sub", encoding="utf-8")
        c = cfg_teste(); c.public = tmp_path
        (tmp_path.parent / "segredo.txt").write_text("não pode sair", encoding="utf-8")
        async with TestClient(TestServer(criar_app(c, DiscordFalso(), Banco(":memory:")))) as cli:
            r = await cli.get("/")
            assert r.status == 200 and "frame-ancestors 'none'" in r.headers["Content-Security-Policy"] and r.headers["X-Content-Type-Options"] == "nosniff"
            assert (await cli.get("/sub/")).status == 200 and (await (await cli.get("/sub")).text()) == "sub"
            r = await cli.get("/nao-existe")
            assert r.status == 404 and "nada" in await r.text()
            assert (await cli.get("/..%2fsegredo.txt")).status == 404
            assert (await cli.get("/%2e%2e/segredo.txt")).status == 404
            assert (await cli.get("/saude")).status == 200
            r = await cli.get("/api/eu"); j = await r.json()
            assert j["logado"] is False and r.headers["Cache-Control"] == "no-store"
    asyncio.run(principal())


def test_projetos_publicos_nao_misturam_identidades():
    async def c(cli, banco, dc):
        j = await (await cli.get("/api/publico/projetos")).json()
        por = {p["slug"]: p for p in j["projetos"]}
        assert set(por) == {"anubis", "vulpus", "sonhe"}
        assert "raposa" in por["vulpus"]["frase"].lower() and "raposa" not in por["sonhe"]["resumo"].lower()
        assert "Madotsuki" in por["sonhe"]["resumo"] and "Madotsuki" not in por["vulpus"]["resumo"]
    rodar(c)


def test_importacao_da_kiza_nao_duplica_e_respeita_o_que_ja_existe():
    async def c(cli, banco, dc):
        # o servidor 111... pede parceria pelo site; depois a Kiza informa que ele já é parceiro mega ativo
        await cli.post("/api/parcerias/solicitar", json=FORM, headers=hdr(cli))
        itens = [{"guild_id": "111111111111111111", "nome": "Fãs da Vulpus", "modalidade": "mega", "status": "ativa", "aprovado_em": 1700000000},
                 {"guild_id": "444444444444444444", "nome": "Só da Kiza", "modalidade": "normal", "status": "pausada"},
                 {"guild_id": "555555555555555555", "nome": "Ainda em análise", "modalidade": "normal", "status": "em_analise"},
                 {"guild_id": "x", "nome": "lixo", "modalidade": "normal", "status": "ativa"}, "texto solto"]
        corpo = json.dumps({"parcerias": itens}).encode()
        r = await cli.post("/api/bot/parcerias/sincronizar", **req_kiza(cli, "POST", "/api/bot/parcerias/sincronizar", corpo))
        j = await r.json()
        assert r.status == 200 and j == {"novos": 1, "atualizados": 1, "ignorados": 3}
        assert (await banco.um("SELECT COUNT(*) n FROM parceiros"))["n"] == 2  # 111... reaproveitado, 444... novo
        p = await banco.um("SELECT situacao, origem FROM parceiros WHERE guild_id='444444444444444444'")
        assert p == {"situacao": "suspenso", "origem": "kiza"}
        assert (await banco.um("SELECT modalidade FROM parceiro_projetos pp JOIN parceiros p ON p.id=pp.parceiro_id WHERE p.guild_id='111111111111111111'"))["modalidade"] == "mega"
        r = await cli.post("/api/bot/parcerias/sincronizar", **req_kiza(cli, "POST", "/api/bot/parcerias/sincronizar", corpo))  # repetir não duplica
        assert (await r.json())["novos"] == 0 and (await banco.um("SELECT COUNT(*) n FROM parceiros"))["n"] == 2
        assert (await cli.post("/api/bot/parcerias/sincronizar", data=corpo)).status == 401  # sem assinatura
        # o canal do parceiro vem junto (a Solaris publica nele); canal inválido é ignorado; sem canal novo, o antigo fica
        corpo2 = json.dumps({"parcerias": [{**itens[0], "canal_id": "999999999999999999"}, {**itens[1], "canal_id": "abc"}]}).encode()
        await cli.post("/api/bot/parcerias/sincronizar", **req_kiza(cli, "POST", "/api/bot/parcerias/sincronizar", corpo2))
        assert (await banco.um("SELECT canal_id FROM parceiros WHERE guild_id='111111111111111111'"))["canal_id"] == "999999999999999999"
        assert (await banco.um("SELECT canal_id FROM parceiros WHERE guild_id='444444444444444444'"))["canal_id"] == ""
        await cli.post("/api/bot/parcerias/sincronizar", **req_kiza(cli, "POST", "/api/bot/parcerias/sincronizar", corpo))
        assert (await banco.um("SELECT canal_id FROM parceiros WHERE guild_id='111111111111111111'"))["canal_id"] == "999999999999999999"
    rodar(c)


def test_requisitos_calculados_a_partir_do_convite_e_do_id():
    from servidor.parcerias import checar_requisitos, idade_do_servidor_dias
    # id gerado para 10 dias antes de "agora"
    agora = 1_800_000_000
    gid = str((int((agora - 10 * 86400) * 1000) - 1420070400000) << 22)
    assert idade_do_servidor_dias(gid, agora) == 10 and idade_do_servidor_dias(None) is None and idade_do_servidor_dias("abc") is None
    assert checar_requisitos(200, 90)["atende_mega"] is True
    assert checar_requisitos(200, 30) == {**checar_requisitos(200, 30), "atende_normal": True, "atende_mega": False}
    assert checar_requisitos(10, 90)["atende_normal"] is False
    assert checar_requisitos(None, 90)["atende_normal"] is None

    async def c(cli, banco, dc):
        await cli.post("/api/parcerias/solicitar", json=FORM, headers=hdr(cli))
        await entrar_como(cli, "adm")
        sid = (await (await cli.get("/api/admin/solicitacoes")).json())["solicitacoes"][0]["id"]
        det = await (await cli.get(f"/api/admin/solicitacoes/{sid}")).json()
        assert det["requisitos"]["membros"] == 50 and det["requisitos"]["minimos"]["mega"]["membros"] == 150
    rodar(c)


def test_cargo_do_painel_vale_pelo_nome_sem_emoji():
    from servidor.config import Config
    from servidor.seguranca import cargo_permitido
    cfg = Config()
    assert cargo_permitido(["☥ Anúbis"], cfg) and cargo_permitido(["🧠 Administração"], cfg) and cargo_permitido(["⚜️ Staff | Header"], cfg)
    assert not cargo_permitido(["⚜️ Staff", "🫂 Helper", "Viajante"], cfg) and not cargo_permitido([], cfg)

