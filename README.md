# SITEANUBIS

Site institucional da **ANÚBIS** (organização matriz de VULPUS e SONHE), com formulário de parcerias, painel administrativo e API assinada para a Kiza.

- Python 3.12 + aiohttp, SQLite (arquivo), páginas estáticas geradas por `tools/gerar.py`.
- Sem segredos no navegador: login, cargos e integração com a Kiza acontecem só no servidor.

## Rodar

```
pip install -r requirements.txt
python tools/gerar.py        # gera as páginas em public/
python -m servidor.app       # http://localhost:8000
python -m pytest -q          # 16 testes (requirements-dev.txt)
```

## Variáveis de ambiente

Nenhum valor fica no repositório. Veja `.env.example`.

| Variável | Para quê |
| --- | --- |
| `PORT` | porta (Railway define sozinho) |
| `SITE_URL` | endereço público, ex. `https://exemplo.up.railway.app` |
| `DATA_DIR` | pasta do banco (use um volume persistente) |
| `SEGREDO_SESSAO` | texto longo e aleatório para assinar o estado do login |
| `DISCORD_CLIENT_ID` / `DISCORD_CLIENT_SECRET` | aplicativo do Discord (OAuth2, redirect `SITE_URL/auth/retorno`, escopo `identify`) |
| `DISCORD_BOT_TOKEN` | bot (Solaris) que lê os cargos de quem entra |
| `ANUBIS_GUILD_ID` | servidor da ANÚBIS |
| `PAINEL_CARGOS` | nomes dos cargos que abrem o painel (padrão: Anúbis, Administração, Staff | Header; vale pelo nome sem emoji, então «🧠 Administração» entra)\| Header`) |
| `KIZA_SEGREDO` | segredo compartilhado com a Kiza (`ANUBIS_SITE_SEGREDO` no bot) |
| `CONVITE_ANUBIS` / `CONVITE_VULPUS` / `CONVITE_SONHE` | links de convite (criados pelo dono). Sem eles os botões ficam como "em breve" |

Sem as variáveis do Discord o painel fica fechado (nunca aberto). Sem `KIZA_SEGREDO` a API da Kiza responde 503.

## Fluxo de parcerias

1. Servidor preenche o formulário em `/parcerias/` (projetos: ANÚBIS, VULPUS, SONHE; validações no servidor, honeypot, limite por IP).
2. O convite é resolvido pela API pública do Discord; duplicados são unidos (servidor, convite ou nome) em um só parceiro.
3. Equipe analisa em `/painel/`: aprova, rejeita ou pede informações (exige observação). Parceiro novo só fica ativo na primeira aprovação.
4. Campanha: escolhe parceiro ativo, projeto aprovado e modalidade; vê a **prévia**; **autoriza**. Limite de 1 campanha por parceiro e projeto a cada 7 dias.
5. A Kiza consulta `GET /api/bot/campanhas/pendentes`, publica **no canal de parceria que ela já tem** e devolve o resultado em `POST /api/bot/campanhas/{id}/resultado`. Nada é enviado sem campanha autorizada.
6. A Kiza também envia a lista das parcerias dela em `POST /api/bot/parcerias/sincronizar`, sem duplicar parceiros.

Chamadas da Kiza levam HMAC-SHA256 de `METHOD\npath\nts\nnonce\nbody`, janela de 120 s e nonce de uso único.

## Segurança

CSP sem script/estilo inline, CSRF (header + Origin) em toda escrita, sessão HttpOnly/SameSite, autorização do painel feita no servidor a cada requisição, auditoria de toda ação, limites de taxa no banco.

## Publicar (Railway)

`railway.json` e `Procfile` já estão prontos. Crie um volume, aponte `DATA_DIR` para ele e defina as variáveis acima. O comando de início gera as páginas e sobe o servidor.

## Limites conhecidos

- O login real depende de `DISCORD_CLIENT_ID/SECRET`; nos testes o Discord é simulado.
- Convites são lidos de variáveis de ambiente; o site não cria convites.
