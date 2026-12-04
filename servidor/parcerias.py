"""Regras do programa de parcerias (sem HTTP): solicitações, parceiros, campanhas e auditoria. Tudo passa por aqui e tudo é registrado."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .banco import Banco, MODALIDADES, PROJETOS, SITUACOES_PARCEIRO, STATUS_SOLICITACAO, agora
from .projetos import mensagem_campanha
from .seguranca import limpar, normalizar_nome

INTERVALO_CAMPANHA_S = 7 * 24 * 3600  # no máximo uma divulgação por parceiro e projeto a cada 7 dias


class Recusa(Exception):
    """Erro de regra de negócio, com mensagem própria para quem usa o painel/formulário."""

    def __init__(self, msg: str, codigo: int = 400) -> None:
        super().__init__(msg)
        self.codigo = codigo


async def registrar(banco: Banco, ator_id: str, ator_nome: str, acao: str, alvo_tipo: str, alvo_id, detalhe: str = "") -> None:
    await banco.exec("INSERT INTO logs_admin (ts, ator_id, ator_nome, acao, alvo_tipo, alvo_id, detalhe) VALUES (?,?,?,?,?,?,?)",
                     agora(), str(ator_id), ator_nome[:80], acao, alvo_tipo, str(alvo_id), detalhe[:500])


# ---------------- requisitos (mesmos números do programa da Kiza) ----------------
MIN_NORMAL = {"membros": 50, "dias": 14}
MIN_MEGA = {"membros": 150, "dias": 60}


def idade_do_servidor_dias(guild_id: str | None, agora_ts: int | None = None) -> int | None:
    """Idade do servidor pelo próprio id (todo id do Discord carrega a data de criação)."""
    if not guild_id or not str(guild_id).isdigit():
        return None
    criado = ((int(guild_id) >> 22) + 1420070400000) / 1000
    return max(0, int(((agora_ts or agora()) - criado) // 86400))


def checar_requisitos(membros: int | None, dias: int | None) -> dict:
    """Apoio à decisão da equipe (a decisão continua sendo de uma pessoa). None = não deu para medir."""
    def atende(m: dict):
        if membros is None or dias is None:
            return None
        return membros >= m["membros"] and dias >= m["dias"]
    return {"membros": membros, "dias": dias, "atende_normal": atende(MIN_NORMAL), "atende_mega": atende(MIN_MEGA), "minimos": {"normal": MIN_NORMAL, "mega": MIN_MEGA}}


# ---------------- solicitações ----------------
def _chaves(campos: dict, guild: dict | None) -> list[str]:
    ch = []
    if guild:
        ch.append(f"g:{guild['guild_id']}")
    ch.append(f"c:{campos['codigo_convite'].lower()}")
    ch.append(f"n:{normalizar_nome(campos['nome_servidor'])}")
    return ch


async def registrar_solicitacao(banco: Banco, campos: dict, guild: dict | None, ip_hash: str, solicitante_id: str) -> dict:
    chaves = _chaves(campos, guild)
    projetos = campos["projetos"]

    def corpo(con: sqlite3.Connection) -> dict:
        ts = agora()
        existente = None
        for k in chaves:
            existente = con.execute("SELECT * FROM parceiros WHERE chave = ?", (k,)).fetchone()
            if existente:
                break
        if existente:
            pid = existente["id"]
            # mesma solicitação ainda em análise para os mesmos projetos? não duplica
            abertas = con.execute("SELECT s.id FROM solicitacoes s WHERE s.parceiro_id=? AND s.status IN ('pendente','info_solicitada')", (pid,)).fetchall()
            for a in abertas:
                ja = {r["projeto"] for r in con.execute("SELECT projeto FROM solicitacao_projetos WHERE solicitacao_id=?", (a["id"],))}
                if set(projetos) <= ja:
                    raise Recusa("Já recebemos uma solicitação deste servidor para esses projetos e ela está em análise. Aguarde o retorno da equipe.", 409)
            if guild and existente["chave"] != chaves[0] and not con.execute("SELECT 1 FROM parceiros WHERE chave=?", (chaves[0],)).fetchone():
                con.execute("UPDATE parceiros SET chave=? WHERE id=?", (chaves[0], pid))  # chave mais forte (id do servidor)
            con.execute("UPDATE parceiros SET atualizado_em=?, convite=?, responsavel_nome=?, responsavel_discord=? WHERE id=?",
                        (ts, campos["convite"], campos["responsavel"], campos["discord"], pid))
            novo = False
        else:
            cur = con.execute("INSERT INTO parceiros (chave, nome, guild_id, convite, responsavel_nome, responsavel_discord, situacao, criado_em, atualizado_em) "
                              "VALUES (?,?,?,?,?,?, 'suspenso', ?, ?)",
                              (chaves[0], (guild or {}).get("nome") or campos["nome_servidor"], guild["guild_id"] if guild else None, campos["convite"],
                               campos["responsavel"], campos["discord"], ts, ts))
            pid, novo = cur.lastrowid, True  # só vira 'ativo' quando a primeira solicitação for aprovada
        cur = con.execute("INSERT INTO solicitacoes (parceiro_id, modalidade, descricao, tipo_comunidade, motivo, extra, solicitante_discord_id, ip_hash, criado_em, membros_aprox) "
                          "VALUES (?,?,?,?,?,?,?,?,?,?)", (pid, campos["modalidade"], campos["descricao"], campos["tipo_comunidade"], campos["motivo"],
                                                           campos["extra"], solicitante_id, ip_hash, ts, (guild or {}).get("membros")))
        sid = cur.lastrowid
        con.executemany("INSERT INTO solicitacao_projetos (solicitacao_id, projeto) VALUES (?,?)", [(sid, p) for p in projetos])
        return {"solicitacao_id": sid, "parceiro_id": pid, "parceiro_novo": novo}

    return await banco.transacao(corpo)


async def decidir(banco: Banco, sid: int, acao: str, ator_id: str, ator_nome: str, observacao: str = "") -> dict:
    observacao = limpar(observacao, 1000)
    if acao not in ("aprovar", "rejeitar", "pedir_info"):
        raise Recusa("Ação desconhecida.")
    if acao in ("rejeitar", "pedir_info") and len(observacao) < 5:
        raise Recusa("Escreva o motivo (ou a informação pedida) para registrar a decisão.")

    def corpo(con: sqlite3.Connection) -> dict:
        s = con.execute("SELECT * FROM solicitacoes WHERE id=?", (sid,)).fetchone()
        if not s:
            raise Recusa("Solicitação não encontrada.", 404)
        if s["status"] in ("aprovada", "rejeitada"):
            raise Recusa(f"Esta solicitação já foi {s['status']}.", 409)
        novo = {"aprovar": "aprovada", "rejeitar": "rejeitada", "pedir_info": "info_solicitada"}[acao]
        ts = agora()
        con.execute("UPDATE solicitacoes SET status=?, decidido_em=?, decidido_por=? WHERE id=?",
                    (novo, ts if acao != "pedir_info" else None, ator_id if acao != "pedir_info" else "", sid))
        if acao == "aprovar":
            for r in con.execute("SELECT projeto FROM solicitacao_projetos WHERE solicitacao_id=?", (sid,)).fetchall():
                con.execute("INSERT INTO parceiro_projetos (parceiro_id, projeto, modalidade, desde) VALUES (?,?,?,?) "
                            "ON CONFLICT(parceiro_id, projeto) DO UPDATE SET modalidade = CASE WHEN excluded.modalidade='mega' THEN 'mega' ELSE modalidade END",
                            (s["parceiro_id"], r["projeto"], s["modalidade"], ts))
            con.execute("UPDATE parceiros SET situacao='ativo', atualizado_em=? WHERE id=? AND situacao='suspenso' AND NOT EXISTS "
                        "(SELECT 1 FROM logs_admin WHERE alvo_tipo='parceiro' AND alvo_id=? AND acao='suspender')", (ts, s["parceiro_id"], str(s["parceiro_id"])))
        if observacao:
            con.execute("INSERT INTO observacoes (solicitacao_id, parceiro_id, autor_id, autor_nome, texto, ts) VALUES (?,?,?,?,?,?)",
                        (sid, s["parceiro_id"], ator_id, ator_nome[:80], observacao, ts))
        return {"status": novo, "parceiro_id": s["parceiro_id"]}

    r = await banco.transacao(corpo)
    await registrar(banco, ator_id, ator_nome, {"aprovar": "aprovar_solicitacao", "rejeitar": "rejeitar_solicitacao", "pedir_info": "pedir_informacao"}[acao],
                    "solicitacao", sid, observacao[:200])
    return r


async def observar(banco: Banco, sid: int, ator_id: str, ator_nome: str, texto: str) -> None:
    texto = limpar(texto, 1000)
    if len(texto) < 2:
        raise Recusa("Escreva a observação.")
    s = await banco.um("SELECT parceiro_id FROM solicitacoes WHERE id=?", sid)
    if not s:
        raise Recusa("Solicitação não encontrada.", 404)
    await banco.exec("INSERT INTO observacoes (solicitacao_id, parceiro_id, autor_id, autor_nome, texto, ts) VALUES (?,?,?,?,?,?)",
                     sid, s["parceiro_id"], ator_id, ator_nome[:80], texto, agora())
    await registrar(banco, ator_id, ator_nome, "observacao", "solicitacao", sid)


async def listar_solicitacoes(banco: Banco, q: str = "", projeto: str = "", modalidade: str = "", status: str = "") -> list[dict]:
    where, args = [], []
    if projeto in PROJETOS:
        where.append("EXISTS (SELECT 1 FROM solicitacao_projetos sp WHERE sp.solicitacao_id=s.id AND sp.projeto=?)")
        args.append(projeto)
    if modalidade in MODALIDADES:
        where.append("s.modalidade=?"); args.append(modalidade)
    if status in STATUS_SOLICITACAO:
        where.append("s.status=?"); args.append(status)
    if q:
        like = f"%{limpar(q, 60).lower()}%"
        where.append("(LOWER(p.nome) LIKE ? OR LOWER(p.responsavel_nome) LIKE ? OR LOWER(p.responsavel_discord) LIKE ?)")
        args += [like, like, like]
    sql = ("SELECT s.id, s.status, s.modalidade, s.criado_em, s.decidido_em, s.parceiro_id, p.nome AS parceiro, p.responsavel_nome, "
           "(SELECT GROUP_CONCAT(projeto) FROM solicitacao_projetos WHERE solicitacao_id=s.id) AS projetos "
           "FROM solicitacoes s JOIN parceiros p ON p.id=s.parceiro_id" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY s.id DESC LIMIT 200")
    linhas = await banco.todos(sql, *args)
    for l in linhas:
        l["projetos"] = (l["projetos"] or "").split(",")
    return linhas


async def detalhe_solicitacao(banco: Banco, sid: int) -> dict:
    s = await banco.um("SELECT s.*, p.nome AS parceiro, p.guild_id, p.convite, p.responsavel_nome, p.responsavel_discord, p.situacao AS situacao_parceiro "
                       "FROM solicitacoes s JOIN parceiros p ON p.id=s.parceiro_id WHERE s.id=?", sid)
    if not s:
        raise Recusa("Solicitação não encontrada.", 404)
    s.pop("ip_hash", None)
    s["requisitos"] = checar_requisitos(s.get("membros_aprox"), idade_do_servidor_dias(s.get("guild_id")))
    s["projetos"] = [r["projeto"] for r in await banco.todos("SELECT projeto FROM solicitacao_projetos WHERE solicitacao_id=?", sid)]
    s["observacoes"] = await banco.todos("SELECT autor_nome, texto, ts FROM observacoes WHERE solicitacao_id=? ORDER BY id", sid)
    return s


# ---------------- parceiros ----------------
async def listar_parceiros(banco: Banco, q: str = "", situacao: str = "", projeto: str = "") -> list[dict]:
    where, args = [], []
    if situacao in SITUACOES_PARCEIRO:
        where.append("p.situacao=?"); args.append(situacao)
    if projeto in PROJETOS:
        where.append("EXISTS (SELECT 1 FROM parceiro_projetos pp WHERE pp.parceiro_id=p.id AND pp.projeto=?)"); args.append(projeto)
    if q:
        where.append("LOWER(p.nome) LIKE ?"); args.append(f"%{limpar(q, 60).lower()}%")
    sql = ("SELECT p.id, p.nome, p.guild_id, p.situacao, p.divulgacao_publica, p.criado_em, p.responsavel_nome, p.responsavel_interno, "
           "(SELECT GROUP_CONCAT(projeto || ':' || modalidade) FROM parceiro_projetos WHERE parceiro_id=p.id) AS vinculos "
           "FROM parceiros p" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY p.nome COLLATE NOCASE LIMIT 300")
    linhas = await banco.todos(sql, *args)
    for l in linhas:
        l["vinculos"] = [dict(zip(("projeto", "modalidade"), v.split(":"))) for v in (l["vinculos"] or "").split(",") if v]
    return linhas


async def detalhe_parceiro(banco: Banco, pid: int) -> dict:
    p = await banco.um("SELECT * FROM parceiros WHERE id=?", pid)
    if not p:
        raise Recusa("Parceiro não encontrado.", 404)
    p["vinculos"] = await banco.todos("SELECT projeto, modalidade, desde FROM parceiro_projetos WHERE parceiro_id=?", pid)
    p["solicitacoes"] = await banco.todos("SELECT id, status, modalidade, criado_em FROM solicitacoes WHERE parceiro_id=? ORDER BY id DESC", pid)
    p["campanhas"] = await banco.todos("SELECT id, projeto, modalidade, status, criado_em, enviada_em, responsavel_nome FROM campanhas WHERE parceiro_id=? ORDER BY id DESC", pid)
    p["observacoes"] = await banco.todos("SELECT autor_nome, texto, ts FROM observacoes WHERE parceiro_id=? ORDER BY id DESC LIMIT 50", pid)
    return p


async def editar_parceiro(banco: Banco, pid: int, ator_id: str, ator_nome: str, mudancas: dict) -> dict:
    p = await banco.um("SELECT * FROM parceiros WHERE id=?", pid)
    if not p:
        raise Recusa("Parceiro não encontrado.", 404)
    sets, args, feitos = [], [], []
    if "situacao" in mudancas:
        if mudancas["situacao"] not in SITUACOES_PARCEIRO:
            raise Recusa("Situação inválida.")
        if mudancas["situacao"] != p["situacao"]:
            sets.append("situacao=?"); args.append(mudancas["situacao"])
            feitos.append({"ativo": "reativar", "suspenso": "suspender", "encerrado": "encerrar"}[mudancas["situacao"]])
    if "divulgacao_publica" in mudancas:
        v = 1 if mudancas["divulgacao_publica"] is True else 0
        if v != p["divulgacao_publica"]:
            sets.append("divulgacao_publica=?"); args.append(v); feitos.append("divulgacao_publica_" + ("liga" if v else "desliga"))
    if "responsavel_interno" in mudancas:
        novo = limpar(mudancas["responsavel_interno"], 80)
        if novo != p["responsavel_interno"]:
            sets.append("responsavel_interno=?"); args.append(novo); feitos.append("alterar_responsavel")
    if not sets:
        return {"alterado": False}
    sets.append("atualizado_em=?"); args.append(agora())
    await banco.exec(f"UPDATE parceiros SET {', '.join(sets)} WHERE id=?", *args, pid)
    for f in feitos:
        await registrar(banco, ator_id, ator_nome, f, "parceiro", pid, str({k: v for k, v in mudancas.items() if k != 'texto'})[:200])
    return {"alterado": True}


async def publicos(banco: Banco) -> list[dict]:
    """Só o que o parceiro autorizou divulgar: nome e projetos. Nunca convite, responsável ou id do servidor."""
    linhas = await banco.todos("SELECT p.id, p.nome, (SELECT GROUP_CONCAT(projeto) FROM parceiro_projetos WHERE parceiro_id=p.id) AS projetos, "
                               "(SELECT MAX(destaque) FROM campanhas WHERE parceiro_id=p.id) AS destaque FROM parceiros p "
                               "WHERE p.situacao='ativo' AND p.divulgacao_publica=1 ORDER BY destaque DESC, p.nome COLLATE NOCASE")
    return [{"nome": l["nome"], "projetos": (l["projetos"] or "").split(","), "destaque": bool(l["destaque"])} for l in linhas]


# ---------------- campanhas ----------------
async def criar_campanha(banco: Banco, ator_id: str, ator_nome: str, dados: dict) -> dict:
    pid = dados.get("parceiro_id")
    projeto, modalidade = str(dados.get("projeto", "")), str(dados.get("modalidade", ""))
    if projeto not in PROJETOS:
        raise Recusa("Escolha qual projeto será divulgado.")
    if modalidade not in MODALIDADES:
        raise Recusa("Escolha a modalidade da campanha.")
    p = await banco.um("SELECT * FROM parceiros WHERE id=?", pid if isinstance(pid, int) else -1)
    if not p:
        raise Recusa("Parceiro não encontrado.", 404)
    if p["situacao"] != "ativo":
        raise Recusa("Só é possível preparar campanha para parceiro ativo.", 409)
    if not p["guild_id"]:
        raise Recusa("Este parceiro não tem o servidor identificado. Peça um convite válido antes de preparar a campanha.", 409)
    v = await banco.um("SELECT modalidade FROM parceiro_projetos WHERE parceiro_id=? AND projeto=?", p["id"], projeto)
    if not v:
        raise Recusa("Este parceiro não tem parceria aprovada com esse projeto.", 409)
    if modalidade == "mega" and v["modalidade"] != "mega":
        raise Recusa("Mega parceria só para parceiros aprovados nessa modalidade.", 409)
    extra = limpar(dados.get("mensagem_extra"), 700) if modalidade == "mega" else ""
    cid = await banco.inserir("INSERT INTO campanhas (parceiro_id, projeto, modalidade, mensagem_extra, responsavel_id, responsavel_nome, criado_em, mencao_mutua, destaque) "
                              "VALUES (?,?,?,?,?,?,?,?,?)", p["id"], projeto, modalidade, extra, ator_id, ator_nome[:80], agora(),
                              1 if dados.get("mencao_mutua") is True and modalidade == "mega" else 0, 1 if dados.get("destaque") is True and modalidade == "mega" else 0)
    await registrar(banco, ator_id, ator_nome, "criar_campanha", "campanha", cid, f"{projeto}/{modalidade}")
    return {"id": cid}


async def previa(banco: Banco, cid: int) -> dict:
    c = await banco.um("SELECT c.*, p.nome AS parceiro, p.guild_id FROM campanhas c JOIN parceiros p ON p.id=c.parceiro_id WHERE c.id=?", cid)
    if not c:
        raise Recusa("Campanha não encontrada.", 404)
    return {"campanha": {k: c[k] for k in ("id", "projeto", "modalidade", "status", "parceiro", "responsavel_nome", "mencao_mutua", "destaque")},
            "mensagem": mensagem_campanha(c["projeto"], c["modalidade"], c["parceiro"], c["mensagem_extra"], bool(c["mencao_mutua"]))}


async def autorizar_campanha(banco: Banco, cid: int, ator_id: str, ator_nome: str) -> None:
    def corpo(con: sqlite3.Connection) -> None:
        c = con.execute("SELECT * FROM campanhas WHERE id=?", (cid,)).fetchone()
        if not c:
            raise Recusa("Campanha não encontrada.", 404)
        if c["status"] != "rascunho":
            raise Recusa(f"A campanha está '{c['status']}' e não pode ser autorizada.", 409)
        p = con.execute("SELECT situacao FROM parceiros WHERE id=?", (c["parceiro_id"],)).fetchone()
        if p["situacao"] != "ativo":
            raise Recusa("O parceiro não está ativo.", 409)
        recente = con.execute("SELECT 1 FROM campanhas WHERE parceiro_id=? AND projeto=? AND id<>? AND status IN ('autorizada','enviada') "
                              "AND COALESCE(enviada_em, autorizada_em) > ?", (c["parceiro_id"], c["projeto"], cid, agora() - INTERVALO_CAMPANHA_S)).fetchone()
        if recente:
            raise Recusa("Já houve divulgação deste projeto neste parceiro nos últimos 7 dias. Aguarde para não virar spam.", 409)
        con.execute("UPDATE campanhas SET status='autorizada', autorizada_em=?, autorizada_por=? WHERE id=?", (agora(), ator_id, cid))

    await banco.transacao(corpo)
    await registrar(banco, ator_id, ator_nome, "autorizar_campanha", "campanha", cid)


async def cancelar_campanha(banco: Banco, cid: int, ator_id: str, ator_nome: str) -> None:
    n = await banco.exec("UPDATE campanhas SET status='cancelada' WHERE id=? AND status IN ('rascunho','autorizada')", cid)
    if n == 0:
        raise Recusa("Só campanhas em rascunho ou autorizadas (ainda não enviadas) podem ser canceladas.", 409)
    await registrar(banco, ator_id, ator_nome, "cancelar_campanha", "campanha", cid)


async def listar_campanhas(banco: Banco, status: str = "", projeto: str = "") -> list[dict]:
    where, args = [], []
    if status:
        where.append("c.status=?"); args.append(status)
    if projeto in PROJETOS:
        where.append("c.projeto=?"); args.append(projeto)
    return await banco.todos("SELECT c.id, c.projeto, c.modalidade, c.status, c.criado_em, c.enviada_em, c.responsavel_nome, c.resultado, p.nome AS parceiro "
                             "FROM campanhas c JOIN parceiros p ON p.id=c.parceiro_id" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY c.id DESC LIMIT 200", *args)


# ---------------- API da Kiza ----------------
async def pendentes_para_kiza(banco: Banco) -> list[dict]:
    linhas = await banco.todos("SELECT c.*, p.nome AS parceiro, p.guild_id, p.canal_id AS canal_parceiro FROM campanhas c JOIN parceiros p ON p.id=c.parceiro_id "
                               "WHERE c.status='autorizada' AND p.situacao='ativo' AND p.guild_id IS NOT NULL ORDER BY c.id LIMIT 5")
    return [{"id": c["id"], "guild_id": c["guild_id"], "canal_id": c["canal_parceiro"] or "", "parceiro": c["parceiro"], "projeto": c["projeto"], "modalidade": c["modalidade"],
             "mensagem": mensagem_campanha(c["projeto"], c["modalidade"], c["parceiro"], c["mensagem_extra"], bool(c["mencao_mutua"]))} for c in linhas]


async def resultado_da_kiza(banco: Banco, cid: int, ok: bool, detalhe: str) -> dict:
    """Idempotente: só 'autorizada' vira enviada/falha. Repetir a confirmação não duplica nada."""
    novo = "enviada" if ok else "falha"
    n = await banco.exec("UPDATE campanhas SET status=?, enviada_em=?, resultado=? WHERE id=? AND status='autorizada'", novo,
                         agora() if ok else None, limpar(detalhe, 300), cid)
    if n:
        await registrar(banco, "kiza", "Kiza", "campanha_enviada" if ok else "campanha_falhou", "campanha", cid, limpar(detalhe, 200))
    return {"atualizada": bool(n)}


# ---------------- visão geral e auditoria ----------------
async def resumo(banco: Banco) -> dict:
    um = lambda sql, *a: banco.um(sql, *a)  # noqa: E731
    parceiros = (await um("SELECT COUNT(*) n FROM parceiros WHERE situacao <> 'suspenso' OR EXISTS (SELECT 1 FROM parceiro_projetos WHERE parceiro_id=parceiros.id)"))["n"]
    por_situacao = {r["situacao"]: r["n"] for r in await banco.todos("SELECT situacao, COUNT(*) n FROM parceiros WHERE EXISTS (SELECT 1 FROM parceiro_projetos WHERE parceiro_id=parceiros.id) GROUP BY situacao")}
    por_status = {r["status"]: r["n"] for r in await banco.todos("SELECT status, COUNT(*) n FROM solicitacoes GROUP BY status")}
    por_projeto = {r["projeto"]: r["n"] for r in await banco.todos("SELECT pp.projeto, COUNT(*) n FROM parceiro_projetos pp JOIN parceiros p ON p.id=pp.parceiro_id WHERE p.situacao='ativo' GROUP BY pp.projeto")}
    mega = (await um("SELECT COUNT(*) n FROM campanhas WHERE modalidade='mega' AND status='enviada'"))["n"]
    return {"parceiros": parceiros, "pendentes": por_status.get("pendente", 0) + por_status.get("info_solicitada", 0), "aprovadas": por_status.get("aprovada", 0),
            "rejeitadas": por_status.get("rejeitada", 0), "ativos": por_situacao.get("ativo", 0), "suspensos": por_situacao.get("suspenso", 0),
            "encerrados": por_situacao.get("encerrado", 0), "por_projeto": {p: por_projeto.get(p, 0) for p in PROJETOS}, "mega_realizadas": mega,
            "atividades": await banco.todos("SELECT ts, ator_nome, acao, alvo_tipo, alvo_id FROM logs_admin ORDER BY id DESC LIMIT 10")}


async def auditoria(banco: Banco, acao: str = "", limite: int = 200) -> list[dict]:
    if acao:
        return await banco.todos("SELECT * FROM logs_admin WHERE acao=? ORDER BY id DESC LIMIT ?", acao, limite)
    return await banco.todos("SELECT * FROM logs_admin ORDER BY id DESC LIMIT ?", limite)


# ---------------- importação do que a Kiza já tem ----------------
SITUACAO_DA_KIZA = {"ativa": "ativo", "pausada": "suspenso", "encerrada": "encerrado", "em_analise": None, "recusada": None}
MODALIDADES_KIZA = {"normal": "normal", "mega": "mega"}


async def importar_da_kiza(banco: Banco, itens: list) -> dict:
    """A Kiza já guarda as parcerias da VULPUS. Em vez de duplicar, ela envia (assinado) o que existe e o cadastro central absorve:
    mesmo servidor = mesmo parceiro (chave g:<id>). Só entram campos básicos do convênio (id e nome do servidor, modalidade, situação)."""
    novos = atualizados = ignorados = 0
    for it in itens[:500]:
        if not isinstance(it, dict):
            ignorados += 1
            continue
        gid, nome = str(it.get("guild_id", "")), limpar(it.get("nome"), 80)
        situacao, modalidade = SITUACAO_DA_KIZA.get(str(it.get("status", ""))), MODALIDADES_KIZA.get(str(it.get("modalidade", "")))
        if not gid.isdigit() or len(gid) < 15 or not nome or situacao is None or modalidade is None:
            ignorados += 1
            continue
        ts = agora()
        aprov = it.get("aprovado_em")
        desde = aprov if isinstance(aprov, int) and aprov > 0 else ts
        bruto = str(it.get("canal_id", ""))
        canal = bruto if bruto.isdigit() and len(bruto) >= 15 else ""

        def corpo(con: sqlite3.Connection, gid=gid, nome=nome, situacao=situacao, modalidade=modalidade, desde=desde, ts=ts, canal=canal) -> bool:
            ex = con.execute("SELECT id FROM parceiros WHERE chave=?", (f"g:{gid}",)).fetchone()
            if ex:
                con.execute("UPDATE parceiros SET situacao=?, atualizado_em=?, canal_id=CASE WHEN ?<>'' THEN ? ELSE canal_id END WHERE id=?", (situacao, ts, canal, canal, ex["id"]))
                pid, novo = ex["id"], False
            else:
                cur = con.execute("INSERT INTO parceiros (chave, nome, guild_id, situacao, criado_em, atualizado_em, origem, canal_id) VALUES (?,?,?,?,?,?, 'kiza', ?)",
                                  (f"g:{gid}", nome, gid, situacao, ts, ts, canal))
                pid, novo = cur.lastrowid, True
            con.execute("INSERT INTO parceiro_projetos (parceiro_id, projeto, modalidade, desde) VALUES (?, 'vulpus', ?, ?) "
                        "ON CONFLICT(parceiro_id, projeto) DO UPDATE SET modalidade=excluded.modalidade", (pid, modalidade, desde))
            return novo

        if await banco.transacao(corpo):
            novos += 1
        else:
            atualizados += 1
    if novos or atualizados:
        await registrar(banco, "kiza", "Kiza", "importar_parcerias", "parceiro", "-", f"novos={novos} atualizados={atualizados} ignorados={ignorados}")
    return {"novos": novos, "atualizados": atualizados, "ignorados": ignorados}
