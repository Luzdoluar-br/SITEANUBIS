"""Banco SQLite do site (sqlite3 da biblioteca padrão, em thread à parte). Migrações numeradas via PRAGMA user_version.

Modelo: um parceiro é UM registro (identificado pelo id do servidor do Discord quando dá para descobrir pelo convite);
pode estar ligado a vários projetos. Solicitações e campanhas apontam para o parceiro; nada é apagado, só muda de situação.
"""
from __future__ import annotations

import asyncio
import sqlite3
import time
from pathlib import Path
from typing import Any

PROJETOS = ("anubis", "vulpus", "sonhe")
MODALIDADES = ("normal", "mega")
STATUS_SOLICITACAO = ("pendente", "info_solicitada", "aprovada", "rejeitada")
SITUACOES_PARCEIRO = ("ativo", "suspenso", "encerrado")
STATUS_CAMPANHA = ("rascunho", "autorizada", "enviada", "falha", "cancelada")

MIGRACOES = [
    """
    CREATE TABLE parceiros (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chave TEXT NOT NULL UNIQUE,                 -- 'g:<id do servidor>' | 'c:<código do convite>' | 'n:<nome normalizado>'
        nome TEXT NOT NULL, guild_id TEXT, convite TEXT NOT NULL DEFAULT '',
        responsavel_nome TEXT NOT NULL DEFAULT '', responsavel_discord TEXT NOT NULL DEFAULT '',
        situacao TEXT NOT NULL DEFAULT 'ativo' CHECK (situacao IN ('ativo','suspenso','encerrado')),
        divulgacao_publica INTEGER NOT NULL DEFAULT 0, responsavel_interno TEXT NOT NULL DEFAULT '',
        criado_em INTEGER NOT NULL, atualizado_em INTEGER NOT NULL
    );
    CREATE TABLE parceiro_projetos (
        parceiro_id INTEGER NOT NULL REFERENCES parceiros(id), projeto TEXT NOT NULL CHECK (projeto IN ('anubis','vulpus','sonhe')),
        modalidade TEXT NOT NULL CHECK (modalidade IN ('normal','mega')), desde INTEGER NOT NULL,
        PRIMARY KEY (parceiro_id, projeto)
    );
    CREATE TABLE solicitacoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT, parceiro_id INTEGER NOT NULL REFERENCES parceiros(id),
        modalidade TEXT NOT NULL CHECK (modalidade IN ('normal','mega')),
        descricao TEXT NOT NULL, tipo_comunidade TEXT NOT NULL, motivo TEXT NOT NULL, extra TEXT NOT NULL DEFAULT '',
        solicitante_discord_id TEXT NOT NULL DEFAULT '', ip_hash TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente','info_solicitada','aprovada','rejeitada')),
        criado_em INTEGER NOT NULL, decidido_em INTEGER, decidido_por TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX idx_sol_status ON solicitacoes (status, criado_em);
    CREATE TABLE solicitacao_projetos (
        solicitacao_id INTEGER NOT NULL REFERENCES solicitacoes(id), projeto TEXT NOT NULL CHECK (projeto IN ('anubis','vulpus','sonhe')),
        PRIMARY KEY (solicitacao_id, projeto)
    );
    CREATE TABLE observacoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT, solicitacao_id INTEGER REFERENCES solicitacoes(id), parceiro_id INTEGER REFERENCES parceiros(id),
        autor_id TEXT NOT NULL, autor_nome TEXT NOT NULL, texto TEXT NOT NULL, ts INTEGER NOT NULL
    );
    CREATE TABLE campanhas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, parceiro_id INTEGER NOT NULL REFERENCES parceiros(id),
        projeto TEXT NOT NULL CHECK (projeto IN ('anubis','vulpus','sonhe')), modalidade TEXT NOT NULL CHECK (modalidade IN ('normal','mega')),
        mensagem_extra TEXT NOT NULL DEFAULT '', canal_id TEXT NOT NULL DEFAULT '', responsavel_id TEXT NOT NULL, responsavel_nome TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'rascunho' CHECK (status IN ('rascunho','autorizada','enviada','falha','cancelada')),
        criado_em INTEGER NOT NULL, autorizada_em INTEGER, autorizada_por TEXT NOT NULL DEFAULT '',
        enviada_em INTEGER, resultado TEXT NOT NULL DEFAULT '', mencao_mutua INTEGER NOT NULL DEFAULT 0, destaque INTEGER NOT NULL DEFAULT 0
    );
    CREATE INDEX idx_camp_status ON campanhas (status);
    CREATE TABLE logs_admin (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, ator_id TEXT NOT NULL, ator_nome TEXT NOT NULL,
        acao TEXT NOT NULL, alvo_tipo TEXT NOT NULL, alvo_id TEXT NOT NULL, detalhe TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX idx_logs_ts ON logs_admin (ts);
    CREATE TABLE sessoes (
        id TEXT PRIMARY KEY, discord_id TEXT NOT NULL, nome TEXT NOT NULL, avatar TEXT NOT NULL DEFAULT '', cargos TEXT NOT NULL DEFAULT '',
        csrf TEXT NOT NULL, criada_em INTEGER NOT NULL, expira_em INTEGER NOT NULL
    );
    CREATE TABLE limites (chave TEXT NOT NULL, ts INTEGER NOT NULL);
    CREATE INDEX idx_limites ON limites (chave, ts);
    CREATE TABLE usados (nonce TEXT PRIMARY KEY, ts INTEGER NOT NULL);
    """,
    # 2: origem do parceiro (site | kiza); a campanha não depende mais de canal escolhido no site (a Kiza usa o canal que o parceiro definiu)
    """
    ALTER TABLE parceiros ADD COLUMN origem TEXT NOT NULL DEFAULT 'site';
    """,
    # 3: tamanho aproximado do servidor no momento do pedido (vem do convite)
    """
    ALTER TABLE solicitacoes ADD COLUMN membros_aprox INTEGER;
    """,
    # 4: canal onde a campanha é publicada no servidor do parceiro (vem da importação feita pela Kiza; a Solaris executa as campanhas)
    """
    ALTER TABLE parceiros ADD COLUMN canal_id TEXT NOT NULL DEFAULT '';
    """,
]


class Banco:
    def __init__(self, caminho: Path | str) -> None:
        self.caminho = str(caminho)
        self._lock = asyncio.Lock()
        if self.caminho != ":memory:":
            Path(self.caminho).parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(self.caminho, check_same_thread=False, isolation_level=None)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA foreign_keys=ON")
        if self.caminho != ":memory:":
            self._con.execute("PRAGMA journal_mode=WAL")
        self._migrar()

    def _migrar(self) -> None:
        atual = self._con.execute("PRAGMA user_version").fetchone()[0]
        for i, sql in enumerate(MIGRACOES[atual:], start=atual + 1):
            self._con.executescript("BEGIN;" + sql + f"PRAGMA user_version={i};COMMIT;")

    def _rodar(self, sql: str, args: tuple, modo: str) -> Any:
        cur = self._con.execute(sql, args)
        if modo == "um":
            r = cur.fetchone()
            return dict(r) if r else None
        if modo == "todos":
            return [dict(r) for r in cur.fetchall()]
        return cur.lastrowid if modo == "id" else cur.rowcount

    async def um(self, sql: str, *args) -> dict | None:
        async with self._lock:
            return await asyncio.to_thread(self._rodar, sql, args, "um")

    async def todos(self, sql: str, *args) -> list[dict]:
        async with self._lock:
            return await asyncio.to_thread(self._rodar, sql, args, "todos")

    async def exec(self, sql: str, *args) -> int:
        async with self._lock:
            return await asyncio.to_thread(self._rodar, sql, args, "n")

    async def inserir(self, sql: str, *args) -> int:
        async with self._lock:
            return await asyncio.to_thread(self._rodar, sql, args, "id")

    async def transacao(self, funcao) -> Any:
        """Roda `funcao(con)` (síncrona, com sqlite3.Connection) dentro de BEGIN/COMMIT, tudo ou nada."""
        async with self._lock:
            def corpo():
                self._con.execute("BEGIN")
                try:
                    r = funcao(self._con)
                    self._con.execute("COMMIT")
                    return r
                except BaseException:
                    self._con.execute("ROLLBACK")
                    raise
            return await asyncio.to_thread(corpo)

    def fechar(self) -> None:
        self._con.close()


def agora() -> int:
    return int(time.time())
