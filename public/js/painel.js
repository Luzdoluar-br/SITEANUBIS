/* Painel da equipe. Toda autorização é conferida no servidor; aqui só mostramos e enviamos pedidos (com o token CSRF da sessão).
   Todo texto vindo da API entra na página com textContent (nunca innerHTML), então nada digitado por terceiros vira código. */
(function () {
  "use strict";
  var raiz = document.getElementById("app-painel"), csrf = "", eu = null;
  var ROT = { anubis: "ANÚBIS", vulpus: "VULPUS", sonhe: "SONHE" };
  var STATUS = { pendente: "Pendente", info_solicitada: "Aguardando informações", aprovada: "Aprovada", rejeitada: "Rejeitada", ativo: "Ativo", suspenso: "Suspenso", encerrado: "Encerrado",
                 rascunho: "Rascunho", autorizada: "Autorizada", enviada: "Enviada", falha: "Falhou", cancelada: "Cancelada" };
  var ACOES = { login: "Entrou no painel", login_negado: "Tentativa de acesso negada", nova_solicitacao: "Nova solicitação", aprovar_solicitacao: "Aprovou solicitação", rejeitar_solicitacao: "Rejeitou solicitação",
                pedir_informacao: "Pediu informações", observacao: "Registrou observação", suspender: "Suspendeu parceiro", reativar: "Reativou parceiro", encerrar: "Encerrou parceria",
                alterar_responsavel: "Alterou responsável", divulgacao_publica_liga: "Liberou divulgação pública", divulgacao_publica_desliga: "Retirou divulgação pública",
                criar_campanha: "Criou campanha", autorizar_campanha: "Autorizou campanha", cancelar_campanha: "Cancelou campanha", campanha_enviada: "Campanha enviada", campanha_falhou: "Campanha falhou",
                importar_parcerias: "Importou parcerias da Kiza" };

  function el(tag, attrs, filhos) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { if (k === "texto") e.textContent = attrs[k]; else if (k.indexOf("on") === 0) e.addEventListener(k.slice(2), attrs[k]); else if (attrs[k] !== false && attrs[k] != null) e.setAttribute(k, attrs[k] === true ? "" : attrs[k]); });
    (filhos || []).forEach(function (f) { if (f != null) e.appendChild(typeof f === "string" ? document.createTextNode(f) : f); });
    return e;
  }
  function data(ts) { return ts ? new Date(ts * 1000).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "—"; }
  function badge(s) { return el("span", { class: "sel s-" + s, texto: STATUS[s] || s }); }
  function chips(lista) { return el("span", { class: "chips" }, (lista || []).map(function (p) { return el("span", { class: "etq " + (p.projeto || p), texto: ROT[p.projeto || p] + (p.modalidade ? " · " + p.modalidade : "") }); })); }

  function api(metodo, url, corpo) {
    var o = { method: metodo, headers: {}, credentials: "same-origin" };
    if (metodo !== "GET") { o.headers["Content-Type"] = "application/json"; o.headers["X-CSRF"] = csrf; o.body = JSON.stringify(corpo || {}); }
    return fetch(url, o).then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) { var e = new Error(j.erro || "Erro " + r.status); e.status = r.status; throw e; } return j; }); });
  }
  var avisoEl = null;
  function dizer(texto, tipo) { if (!avisoEl) return; avisoEl.textContent = ""; if (texto) avisoEl.appendChild(el("div", { class: "aviso " + (tipo || "ok"), texto: texto })); }
  function falha(e) { if (e.status === 401 || e.status === 403) { dizer(e.message + " Se acabou de mudar de cargo, entre de novo.", "mau"); } else dizer(e.message, "mau"); }

  /* ---------- telas de acesso ---------- */
  function telaEntrada(msg) {
    raiz.textContent = "";
    var erro = new URLSearchParams(location.search).get("erro");
    var m = { login: "Não foi possível concluir o login. Tente de novo.", sem_acesso: "Seu cargo na ANÚBIS não dá acesso ao painel.", muitas: "Muitas tentativas. Aguarde alguns minutos." }[erro];
    raiz.appendChild(el("div", { class: "cartao entrada-painel" }, [
      el("h2", { texto: "Entrar com o Discord" }),
      el("p", { texto: "O acesso é liberado pelos cargos da ANÚBIS: Anúbis, Administração ou Staff | Header." }),
      m || msg ? el("div", { class: "aviso mau", texto: m || msg }) : null,
      eu && eu.login_ligado ? el("a", { class: "botao ouro", href: "/auth/entrar", texto: "Entrar com o Discord" }) : el("div", { class: "aviso", texto: "O login pelo Discord ainda não foi configurado neste ambiente." })
    ]));
  }
  function telaSemAcesso() {
    raiz.textContent = "";
    raiz.appendChild(el("div", { class: "cartao entrada-painel" }, [el("h2", { texto: "Sem acesso" }), el("p", { texto: "Você entrou como " + eu.nome + ", mas seu cargo na ANÚBIS não libera o painel." }),
      el("button", { class: "botao", onclick: sair, texto: "Sair" })]));
  }
  function sair() { fetch("/auth/sair", { method: "POST", headers: { "X-CSRF": csrf }, credentials: "same-origin" }).then(function () { location.href = "/painel/"; }); }

  /* ---------- casca ---------- */
  var ABAS = [["geral", "Visão geral"], ["solicitacoes", "Solicitações"], ["parceiros", "Parceiros"], ["campanhas", "Campanhas"], ["auditoria", "Auditoria"]];
  var corpoEl = null;
  function casca() {
    raiz.textContent = "";
    var barra = el("div", { class: "barra-painel" }, [
      el("nav", { class: "abas", role: "tablist", "aria-label": "Seções do painel" }, ABAS.map(function (a) { return el("button", { class: "aba", role: "tab", "data-aba": a[0], onclick: function () { irPara(a[0]); }, texto: a[1] }); })),
      el("div", { class: "quem" }, [el("span", { texto: eu.nome }), el("button", { class: "botao pequeno", onclick: sair, texto: "Sair" })])
    ]);
    avisoEl = el("div", { class: "avisos", role: "status", "aria-live": "polite" });
    corpoEl = el("div", { class: "corpo-painel" });
    raiz.appendChild(barra); raiz.appendChild(avisoEl); raiz.appendChild(corpoEl);
    irPara((location.hash || "#geral").slice(1));
  }
  function irPara(aba) {
    if (!ABAS.some(function (a) { return a[0] === aba; })) aba = "geral";
    location.hash = aba; dizer("");
    raiz.querySelectorAll(".aba").forEach(function (b) { var on = b.getAttribute("data-aba") === aba; b.classList.toggle("ativa", on); b.setAttribute("aria-selected", on ? "true" : "false"); });
    corpoEl.textContent = ""; ({ geral: vGeral, solicitacoes: vSolicitacoes, parceiros: vParceiros, campanhas: vCampanhas, auditoria: vAuditoria })[aba]();
  }

  function tabela(cols, linhas, aoClicar) {
    if (!linhas.length) return el("p", { class: "vazio", texto: "Nada por aqui ainda." });
    var t = el("table", { class: "tab" }, [el("thead", {}, [el("tr", {}, cols.map(function (c) { return el("th", { texto: c[0] }); }))]),
      el("tbody", {}, linhas.map(function (l) { var tr = el("tr", aoClicar ? { tabindex: "0", class: "clicavel" } : {}, cols.map(function (c) { var v = c[1](l); return el("td", { "data-rotulo": c[0] }, [v instanceof Node ? v : String(v == null ? "—" : v)]); }));
        if (aoClicar) { tr.addEventListener("click", function () { aoClicar(l); }); tr.addEventListener("keydown", function (e) { if (e.key === "Enter") aoClicar(l); }); } return tr; }))]);
    return el("div", { class: "rolagem" }, [t]);
  }
  function filtro(nome, opcoes, valor, mudou) {
    var s = el("select", { "aria-label": nome }, [el("option", { value: "", texto: nome })].concat(opcoes.map(function (o) { return el("option", { value: o[0], texto: o[1] }); })));
    s.value = valor || ""; s.addEventListener("change", function () { mudou(s.value); }); return s;
  }
  var PROJ = Object.keys(ROT).map(function (k) { return [k, ROT[k]]; }), MOD = [["normal", "Normal"], ["mega", "Mega"]];

  /* ---------- visão geral ---------- */
  function vGeral() {
    api("GET", "/api/admin/resumo").then(function (r) {
      var cart = function (n, rot) { return el("div", { class: "numerao" }, [el("b", { texto: String(n) }), el("span", { texto: rot })]); };
      var max = Math.max(1, r.por_projeto.anubis, r.por_projeto.vulpus, r.por_projeto.sonhe);
      corpoEl.appendChild(el("div", { class: "numeros" }, [cart(r.parceiros, "Parceiros cadastrados"), cart(r.pendentes, "Solicitações pendentes"), cart(r.aprovadas, "Parcerias aprovadas"),
        cart(r.ativos, "Parceiros ativos"), cart(r.suspensos, "Suspensos"), cart(r.mega_realizadas, "Mega parcerias realizadas")]));
      corpoEl.appendChild(el("div", { class: "grade g2" }, [
        el("div", { class: "cartao" }, [el("h3", { texto: "Parceiros ativos por projeto" })].concat(Object.keys(ROT).map(function (k) {
          var barra = el("i", { class: "barra b-" + k }); barra.style.width = Math.round(r.por_projeto[k] / max * 100) + "%";
          return el("div", { class: "linha-barra" }, [el("span", { texto: ROT[k] }), el("div", { class: "trilho" }, [barra]), el("b", { texto: String(r.por_projeto[k]) })]); }))),
        el("div", { class: "cartao" }, [el("h3", { texto: "Atividades recentes" }), r.atividades.length ? el("ul", { class: "ativ" }, r.atividades.map(function (a) {
          return el("li", {}, [el("time", { texto: data(a.ts) }), " ", el("strong", { texto: a.ator_nome }), " · " + (ACOES[a.acao] || a.acao)]); })) : el("p", { class: "vazio", texto: "Sem atividades ainda." })])
      ]));
    }).catch(falha);
  }

  /* ---------- solicitações ---------- */
  var fs = { q: "", projeto: "", modalidade: "", status: "" };
  function vSolicitacoes() {
    var busca = el("input", { type: "text", placeholder: "Buscar por servidor ou responsável", "aria-label": "Buscar", value: fs.q });
    var lista = el("div"), detalhe = el("div", { class: "detalhe" });
    function carregar() {
      api("GET", "/api/admin/solicitacoes?" + new URLSearchParams(fs)).then(function (r) {
        lista.textContent = ""; lista.appendChild(tabela([["#", function (l) { return String(l.id).padStart(6, "0"); }], ["Servidor", function (l) { return l.parceiro; }], ["Projetos", function (l) { return chips(l.projetos); }],
          ["Modalidade", function (l) { return l.modalidade; }], ["Situação", function (l) { return badge(l.status); }], ["Recebida", function (l) { return data(l.criado_em); }]], r.solicitacoes, abrir));
      }).catch(falha);
    }
    busca.addEventListener("input", function () { fs.q = busca.value; clearTimeout(busca._t); busca._t = setTimeout(carregar, 250); });
    corpoEl.appendChild(el("div", { class: "filtros" }, [busca, filtro("Projeto", PROJ, fs.projeto, function (v) { fs.projeto = v; carregar(); }), filtro("Modalidade", MOD, fs.modalidade, function (v) { fs.modalidade = v; carregar(); }),
      filtro("Situação", [["pendente", "Pendente"], ["info_solicitada", "Aguardando informações"], ["aprovada", "Aprovada"], ["rejeitada", "Rejeitada"]], fs.status, function (v) { fs.status = v; carregar(); })]));
    corpoEl.appendChild(lista); corpoEl.appendChild(detalhe); carregar();

    function abrir(l) {
      api("GET", "/api/admin/solicitacoes/" + l.id).then(function (s) {
        detalhe.textContent = "";
        var rq = s.requisitos, sim = function (v) { return v === null ? "não foi possível medir" : v ? "atende" : "não atende"; };
        var obs = el("textarea", { placeholder: "Observação interna ou mensagem para o registro (obrigatória ao rejeitar ou pedir informações)", "aria-label": "Observação" });
        function decidir(acao) { api("POST", "/api/admin/solicitacoes/" + s.id + "/decisao", { acao: acao, observacao: obs.value }).then(function () { dizer("Decisão registrada.", "ok"); carregar(); abrir(l); }).catch(falha); }
        var final = s.status === "aprovada" || s.status === "rejeitada";
        detalhe.appendChild(el("div", { class: "cartao" }, [
          el("h3", { texto: "Solicitação " + String(s.id).padStart(6, "0") + " · " + s.parceiro }),
          el("p", {}, [badge(s.status), " ", chips(s.projetos.map(function (p) { return { projeto: p }; })), " · " + s.modalidade]),
          el("dl", { class: "ficha" }, [
            el("dt", { texto: "Responsável" }), el("dd", { texto: s.responsavel_nome + " (" + s.responsavel_discord + ")" }),
            el("dt", { texto: "Servidor" }), el("dd", { texto: (s.guild_id || "não identificado") + " · convite " + s.convite }),
            el("dt", { texto: "Tamanho e idade" }), el("dd", { texto: (rq.membros == null ? "?" : rq.membros) + " membros · " + (rq.dias == null ? "?" : rq.dias) + " dias" }),
            el("dt", { texto: "Requisitos" }), el("dd", { texto: "Normal (50 membros, 14 dias): " + sim(rq.atende_normal) + " · Mega (150 membros, 60 dias): " + sim(rq.atende_mega) }),
            el("dt", { texto: "Tipo" }), el("dd", { texto: s.tipo_comunidade }),
            el("dt", { texto: "Descrição" }), el("dd", { texto: s.descricao }), el("dt", { texto: "Motivo" }), el("dd", { texto: s.motivo }), s.extra ? el("dt", { texto: "Extra" }) : null, s.extra ? el("dd", { texto: s.extra }) : null
          ]),
          el("h4", { texto: "Observações" }), s.observacoes.length ? el("ul", { class: "ativ" }, s.observacoes.map(function (o) { return el("li", {}, [el("time", { texto: data(o.ts) }), " ", el("strong", { texto: o.autor_nome }), ": " + o.texto]); })) : el("p", { class: "vazio", texto: "Nenhuma ainda." }),
          obs,
          el("div", { class: "acoes" }, [
            el("button", { class: "botao pequeno", onclick: function () { if (obs.value.trim().length < 2) return dizer("Escreva a observação.", "mau"); api("POST", "/api/admin/solicitacoes/" + s.id + "/observacao", { texto: obs.value }).then(function () { abrir(l); }).catch(falha); }, texto: "Só registrar observação" }),
            final ? null : el("button", { class: "botao pequeno", onclick: function () { decidir("pedir_info"); }, texto: "Pedir informações" }),
            final ? null : el("button", { class: "botao pequeno perigo", onclick: function () { decidir("rejeitar"); }, texto: "Rejeitar" }),
            final ? null : el("button", { class: "botao ouro pequeno", onclick: function () { decidir("aprovar"); }, texto: "Aprovar" })
          ])
        ]));
        detalhe.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }).catch(falha);
    }
  }

  /* ---------- parceiros ---------- */
  var fp = { q: "", situacao: "", projeto: "" };
  function vParceiros() {
    var lista = el("div"), detalhe = el("div", { class: "detalhe" });
    var busca = el("input", { type: "text", placeholder: "Buscar parceiro", "aria-label": "Buscar", value: fp.q });
    function carregar() {
      api("GET", "/api/admin/parceiros?" + new URLSearchParams(fp)).then(function (r) {
        lista.textContent = ""; lista.appendChild(tabela([["Parceiro", function (l) { return l.nome; }], ["Projetos", function (l) { return chips(l.vinculos); }], ["Situação", function (l) { return badge(l.situacao); }],
          ["Divulgação pública", function (l) { return l.divulgacao_publica ? "sim" : "não"; }], ["Responsável interno", function (l) { return l.responsavel_interno || "—"; }], ["Desde", function (l) { return data(l.criado_em); }]], r.parceiros, abrir));
      }).catch(falha);
    }
    busca.addEventListener("input", function () { fp.q = busca.value; clearTimeout(busca._t); busca._t = setTimeout(carregar, 250); });
    corpoEl.appendChild(el("div", { class: "filtros" }, [busca, filtro("Situação", [["ativo", "Ativo"], ["suspenso", "Suspenso"], ["encerrado", "Encerrado"]], fp.situacao, function (v) { fp.situacao = v; carregar(); }),
      filtro("Projeto", PROJ, fp.projeto, function (v) { fp.projeto = v; carregar(); })]));
    corpoEl.appendChild(lista); corpoEl.appendChild(detalhe); carregar();

    function abrir(l) {
      api("GET", "/api/admin/parceiros/" + l.id).then(function (p) {
        detalhe.textContent = "";
        var sit = el("select", { "aria-label": "Situação" }, [["ativo", "Ativo"], ["suspenso", "Suspenso"], ["encerrado", "Encerrado"]].map(function (o) { return el("option", { value: o[0], texto: o[1] }); })); sit.value = p.situacao;
        var pub = el("input", { type: "checkbox", id: "pub-" + p.id }); pub.checked = !!p.divulgacao_publica;
        var resp = el("input", { type: "text", maxlength: "80", placeholder: "Quem da equipe acompanha", "aria-label": "Responsável interno", value: p.responsavel_interno || "" });
        detalhe.appendChild(el("div", { class: "cartao" }, [
          el("h3", { texto: p.nome }), el("p", {}, [badge(p.situacao), " ", chips(p.vinculos), p.origem === "kiza" ? " · veio do cadastro da Kiza" : ""]),
          el("dl", { class: "ficha" }, [el("dt", { texto: "Servidor" }), el("dd", { texto: (p.guild_id || "não identificado") + (p.convite ? " · " + p.convite : "") }),
            el("dt", { texto: "Responsável" }), el("dd", { texto: (p.responsavel_nome || "—") + (p.responsavel_discord ? " (" + p.responsavel_discord + ")" : "") })]),
          el("div", { class: "form-linha" }, [el("label", {}, ["Situação ", sit]), el("label", { class: "ck" }, [pub, " Pode aparecer na página pública"]), el("label", {}, ["Responsável interno ", resp]),
            el("button", { class: "botao ouro pequeno", onclick: function () { api("POST", "/api/admin/parceiros/" + p.id, { situacao: sit.value, divulgacao_publica: pub.checked, responsavel_interno: resp.value }).then(function (r) { dizer(r.alterado ? "Parceiro atualizado." : "Nada mudou.", "ok"); carregar(); abrir(l); }).catch(falha); }, texto: "Salvar" })]),
          el("h4", { texto: "Solicitações" }), tabela([["#", function (x) { return String(x.id).padStart(6, "0"); }], ["Modalidade", function (x) { return x.modalidade; }], ["Situação", function (x) { return badge(x.status); }], ["Data", function (x) { return data(x.criado_em); }]], p.solicitacoes),
          el("h4", { texto: "Histórico de divulgações" }), tabela([["#", function (x) { return x.id; }], ["Projeto", function (x) { return ROT[x.projeto]; }], ["Modalidade", function (x) { return x.modalidade; }], ["Situação", function (x) { return badge(x.status); }],
            ["Enviada", function (x) { return data(x.enviada_em); }], ["Responsável", function (x) { return x.responsavel_nome; }]], p.campanhas),
          el("h4", { texto: "Observações administrativas" }), p.observacoes.length ? el("ul", { class: "ativ" }, p.observacoes.map(function (o) { return el("li", {}, [el("time", { texto: data(o.ts) }), " ", el("strong", { texto: o.autor_nome }), ": " + o.texto]); })) : el("p", { class: "vazio", texto: "Nenhuma." }),
          p.situacao === "ativo" && p.vinculos.length && p.guild_id ? el("div", { class: "acoes" }, [el("button", { class: "botao pequeno", onclick: function () { irPara("campanhas"); setTimeout(function () { novaCampanha(p); }, 50); }, texto: "Preparar campanha" })]) : null
        ]));
        detalhe.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }).catch(falha);
    }
  }

  /* ---------- campanhas ---------- */
  var fc = { status: "", projeto: "" }, campForm = null;
  function vCampanhas() {
    var lista = el("div"), area = el("div", { class: "detalhe" }); campForm = area;
    function carregar() {
      api("GET", "/api/admin/campanhas?" + new URLSearchParams(fc)).then(function (r) {
        lista.textContent = ""; lista.appendChild(tabela([["#", function (c) { return c.id; }], ["Parceiro", function (c) { return c.parceiro; }], ["Projeto divulgado", function (c) { return ROT[c.projeto]; }], ["Modalidade", function (c) { return c.modalidade; }],
          ["Situação", function (c) { return badge(c.status); }], ["Responsável", function (c) { return c.responsavel_nome; }], ["Criada", function (c) { return data(c.criado_em); }], ["Enviada", function (c) { return data(c.enviada_em); }]], r.campanhas, previa));
      }).catch(falha);
    }
    corpoEl.appendChild(el("div", { class: "filtros" }, [filtro("Situação", [["rascunho", "Rascunho"], ["autorizada", "Autorizada"], ["enviada", "Enviada"], ["falha", "Falhou"], ["cancelada", "Cancelada"]], fc.status, function (v) { fc.status = v; carregar(); }),
      filtro("Projeto", PROJ, fc.projeto, function (v) { fc.projeto = v; carregar(); }), el("button", { class: "botao ouro pequeno", onclick: function () { novaCampanha(null); }, texto: "Nova campanha" })]));
    corpoEl.appendChild(lista); corpoEl.appendChild(area); carregar();
    window.__carregarCampanhas = carregar;
  }
  function novaCampanha(parceiro) {
    if (!campForm) return;
    api("GET", "/api/admin/parceiros?situacao=ativo").then(function (r) {
      var ops = r.parceiros.filter(function (p) { return p.vinculos.length; });
      var selP = el("select", { "aria-label": "Parceiro" }, ops.map(function (p) { return el("option", { value: p.id, texto: p.nome }); }));
      var selJ = el("select", { "aria-label": "Projeto divulgado" }), selM = el("select", { "aria-label": "Modalidade" }, [el("option", { value: "normal", texto: "Divulgação normal" }), el("option", { value: "mega", texto: "Mega parceria" })]);
      var msg = el("textarea", { maxlength: "700", placeholder: "Mensagem personalizada (só na mega parceria)", "aria-label": "Mensagem personalizada" });
      var mut = el("input", { type: "checkbox" }), dest = el("input", { type: "checkbox" });
      function vinc() { var p = ops.filter(function (x) { return String(x.id) === selP.value; })[0]; selJ.textContent = ""; (p ? p.vinculos : []).forEach(function (v) { selJ.appendChild(el("option", { value: v.projeto, texto: ROT[v.projeto] })); }); }
      selP.addEventListener("change", vinc); if (parceiro) selP.value = parceiro.id; vinc();
      function mudaMod() { var mega = selM.value === "mega"; msg.disabled = !mega; mut.disabled = !mega; dest.disabled = !mega; } selM.addEventListener("change", mudaMod); mudaMod();
      campForm.textContent = "";
      campForm.appendChild(el("div", { class: "cartao" }, [el("h3", { texto: "Nova campanha" }), ops.length ? null : el("p", { class: "vazio", texto: "Nenhum parceiro ativo com projeto aprovado. Aprove uma solicitação primeiro." }),
        el("div", { class: "form-col" }, [el("label", {}, ["Parceiro ", selP]), el("label", {}, ["Projeto que será divulgado ", selJ]), el("label", {}, ["Modalidade ", selM]), msg,
          el("label", { class: "ck" }, [mut, " Incluir menção mútua"]), el("label", { class: "ck" }, [dest, " Destacar o parceiro na página pública"])]),
        el("p", { class: "dica", texto: "A Solaris publica no canal de parceria do servidor do parceiro, onde ela foi convidada e tem permissão. Só depois de você autorizar." }),
        el("div", { class: "acoes" }, [el("button", { class: "botao ouro pequeno", disabled: !ops.length, onclick: function () {
          api("POST", "/api/admin/campanhas", { parceiro_id: parseInt(selP.value, 10), projeto: selJ.value, modalidade: selM.value, mensagem_extra: msg.value, mencao_mutua: mut.checked, destaque: dest.checked })
            .then(function (c) { dizer("Campanha criada como rascunho. Confira a prévia antes de autorizar.", "ok"); if (window.__carregarCampanhas) window.__carregarCampanhas(); previa({ id: c.id }); }).catch(falha); }, texto: "Criar rascunho" })])]));
      campForm.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }).catch(falha);
  }
  function previa(c) {
    api("GET", "/api/admin/campanhas/" + c.id + "/previa").then(function (p) {
      var m = p.mensagem, k = p.campanha;
      var emb = el("div", { class: "embed" }, [el("b", { texto: m.titulo }), el("p", { texto: m.descricao })].concat(m.campos.map(function (f) { return el("div", { class: "embed-campo" }, [el("strong", { texto: f[0] }), el("span", { texto: f[1] })]); })).concat([el("small", { texto: m.rodape })]));
      emb.style.borderLeftColor = m.cor;
      campForm.textContent = "";
      campForm.appendChild(el("div", { class: "cartao" }, [el("h3", { texto: "Prévia da campanha #" + k.id + " · " + k.parceiro }), el("p", {}, [badge(k.status), " " + ROT[k.projeto] + " · " + k.modalidade]),
        el("p", { class: "dica", texto: "É exatamente o que a Solaris vai publicar." }), emb,
        el("div", { class: "acoes" }, [
          k.status === "rascunho" ? el("button", { class: "botao ouro pequeno", onclick: function () { api("POST", "/api/admin/campanhas/" + k.id + "/autorizar").then(function () { dizer("Campanha autorizada. A Kiza publica na próxima verificação (poucos minutos).", "ok"); window.__carregarCampanhas && window.__carregarCampanhas(); previa(c); }).catch(falha); }, texto: "Autorizar envio" }) : null,
          k.status === "rascunho" || k.status === "autorizada" ? el("button", { class: "botao pequeno perigo", onclick: function () { api("POST", "/api/admin/campanhas/" + k.id + "/cancelar").then(function () { dizer("Campanha cancelada.", "ok"); window.__carregarCampanhas && window.__carregarCampanhas(); previa(c); }).catch(falha); }, texto: "Cancelar" }) : null])]));
      campForm.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }).catch(falha);
  }

  /* ---------- auditoria ---------- */
  function vAuditoria() {
    var lista = el("div"), sel = filtro("Ação", Object.keys(ACOES).map(function (k) { return [k, ACOES[k]]; }), "", function (v) { carregar(v); });
    function carregar(a) {
      api("GET", "/api/admin/auditoria" + (a ? "?acao=" + encodeURIComponent(a) : "")).then(function (r) {
        lista.textContent = ""; lista.appendChild(tabela([["Quando", function (l) { return data(l.ts); }], ["Quem", function (l) { return l.ator_nome; }], ["Ação", function (l) { return ACOES[l.acao] || l.acao; }], ["Alvo", function (l) { return l.alvo_tipo + " " + l.alvo_id; }], ["Detalhe", function (l) { return l.detalhe || "—"; }]], r.registros));
      }).catch(falha);
    }
    corpoEl.appendChild(el("div", { class: "filtros" }, [sel])); corpoEl.appendChild(lista); carregar("");
  }

  fetch("/api/eu", { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (j) {
    eu = j; csrf = j.csrf || "";
    if (!j.logado) return telaEntrada();
    if (!j.permitido) return telaSemAcesso();
    casca();
  }).catch(function () { raiz.textContent = "Não foi possível falar com o servidor."; });
})();
