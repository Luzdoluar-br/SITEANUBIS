"""Gera as páginas estáticas de public/ a partir de um molde único (cabeçalho, rodapé, scripts) e do conteúdo de cada página.
Uso:  python tools/gerar.py
Assim o menu, o rodapé e os cabeçalhos de segurança (sem script/estilo inline) ficam iguais em todas as páginas."""
from __future__ import annotations

from pathlib import Path

PUB = Path(__file__).resolve().parent.parent / "public"

MARCA = ('<svg viewBox="0 0 32 32" aria-hidden="true"><defs><radialGradient id="mg" cx="50%" cy="50%" r="50%"><stop offset="60%" stop-color="#000"/><stop offset="100%" stop-color="#1a1205"/></radialGradient></defs>'
         '<ellipse cx="16" cy="16" rx="15" ry="5" fill="none" stroke="#f5b942" stroke-width="1.4" transform="rotate(-18 16 16)" opacity=".9"/>'
         '<circle cx="16" cy="16" r="7.2" fill="url(#mg)" stroke="#f5b942" stroke-width="1"/>'
         '<path d="M3.2 20.6C7 23 12 22.2 16 22.2" fill="none" stroke="#f5b942" stroke-width="1.4" stroke-linecap="round" transform="rotate(-18 16 16)" opacity=".95"/></svg>')

MENU = [("/ecossistema/", "Ecossistema"), ("/projetos/", "Projetos"), ("/parcerias/", "Parcerias")]


def molde(titulo: str, descricao: str, corpo: str, ativo: str = "", classe: str = "", scripts: tuple = (), extra_css: tuple = ()) -> str:
    itens = "".join(f'<li><a href="{h}"{" aria-current=\"page\"" if h == ativo else ""}>{n}</a></li>' for h, n in MENU)
    css = "".join(f'<link rel="stylesheet" href="{c}">' for c in ("/css/site.css",) + extra_css)
    js = "".join(f'<script src="{s}" defer></script>' for s in ("/js/site.js",) + scripts)
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo}</title>
<meta name="description" content="{descricao}">
<meta name="theme-color" content="#05060b">
<meta property="og:title" content="{titulo}"><meta property="og:description" content="{descricao}"><meta property="og:type" content="website">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/fonts/sora.woff2" as="font" type="font/woff2" crossorigin>
{css}
</head>
<body class="{classe}">
<a class="pular" href="#conteudo">Pular para o conteúdo</a>
<header class="nav">
  <div class="nav-in">
    <a class="marca" href="/" aria-label="ANÚBIS, página inicial">{MARCA}<span>ANÚBIS</span></a>
    <button class="hamb" aria-label="Abrir menu" aria-expanded="false" aria-controls="menu">☰</button>
    <nav aria-label="Principal"><ul class="menu" id="menu">{itens}<li><a class="entrar" href="/painel/">Equipe</a></li></ul></nav>
  </div>
</header>
<main id="conteudo">
{corpo}
</main>
<footer class="rodape">
  <div class="rodape-in">
    <div><a class="marca" href="/">{MARCA}<span>ANÚBIS</span></a>
      <p class="vazio">O centro administrativo do ecossistema.</p></div>
    <div><h4>Explorar</h4><ul><li><a href="/ecossistema/">Ecossistema</a></li><li><a href="/projetos/">Projetos</a></li><li><a href="/parcerias/">Parcerias</a></li></ul></div>
    <div><h4>Projetos</h4><ul><li><a href="/projetos/vulpus/">VULPUS</a></li><li><a href="/projetos/sonhe/">SONHE</a></li><li><a href="/painel/">Área da equipe</a></li></ul></div>
  </div>
  <p class="nota">ANÚBIS é a organização matriz de VULPUS e SONHE. Cada projeto mantém a própria comunidade e identidade; a administração é compartilhada.</p>
</footer>
{js}
</body>
</html>
"""


def cena(tipo: str = "hero") -> str:
    return f'<div class="cena"><canvas data-cena="{tipo}" aria-hidden="true"></canvas></div>'


def mundo(slug: str, simbolo: str, nome: str, papel: str, texto: str, href: str) -> str:
    return (f'<a class="cartao mundo {slug} aparece" href="{href}"><div class="ar" aria-hidden="true"></div><div class="corpo">'
            f'<span class="papel">{simbolo} {papel}</span><h3>{nome}</h3><p>{texto}</p><span class="ir">Conhecer {nome}</span></div></a>')


# ============================================================ páginas
def pg_inicio() -> str:
    corpo = f"""
<section class="hero">
  {cena('hero')}<div class="vinheta"></div>
  <div class="hero-txt">
    <p class="sobrenome">Organização matriz</p>
    <h1>ANÚBIS</h1>
    <p class="lide">O centro gravitacional de um pequeno ecossistema de mundos. Administra, conecta e coordena os projetos VULPUS e SONHE.</p>
    <div class="acoes"><a class="botao ouro" href="/ecossistema/">Conhecer o ecossistema</a><a class="botao" href="/parcerias/">Programa de parcerias</a></div>
  </div>
  <div class="rolar" aria-hidden="true">Rolar</div>
</section>

<section class="secao">
  <div class="in">
    <p class="rotulo aparece">Como a rede funciona</p>
    <h2 class="aparece">Uma matriz, dois mundos, uma equipe.</h2>
    <p class="intro aparece">A ANÚBIS concentra o que precisa de método: administração, atendimento, processos disciplinares, parcerias e documentação. Os projetos ficam livres para fazer o que sabem: ter comunidade, personalidade e história.</p>
    <div class="grade g3">
      <div class="cartao aparece"><span class="numero">01</span><h3>Administração central</h3><p>Equipe, decisões, auditoria e registros vivem em um só lugar. Quem administra não precisa alternar entre servidores para encontrar o que procura.</p></div>
      <div class="cartao aparece"><span class="numero">02</span><h3>Projetos com identidade própria</h3><p>VULPUS e SONHE têm cada um a sua comunidade, o seu servidor de Minecraft e a sua atmosfera. A centralização é administrativa, nunca de identidade.</p></div>
      <div class="cartao aparece"><span class="numero">03</span><h3>Uma única equipe</h3><p>Helper, Staff, Header e Administração são os mesmos cargos nos três servidores, com permissões coerentes em cada um.</p></div>
    </div>
  </div>
</section>

<section class="secao escura">
  <div class="in">
    <p class="rotulo aparece">Os projetos</p>
    <h2 class="aparece">Dois mundos em órbita.</h2>
    <p class="intro aparece">Cada projeto é uma comunidade completa. Entre pelo que combina com você.</p>
    <div class="grade g2">
      {mundo('vulpus', '🦊', 'VULPUS', 'Comunidade e servidor Minecraft', 'Uma comunidade de Minecraft Bedrock de atmosfera quente e medieval, guiada por raposas e pela mascote Kiza.', '/projetos/vulpus/')}
      {mundo('sonhe', '🌙', 'SONHE', 'Comunidade e universo narrativo', 'Um subúrbio onírico, nostálgico e misterioso, com expedições, registros de campo e a Madotsuki.', '/projetos/sonhe/')}
    </div>
    <div class="acoes aparece"><a class="botao" data-convite="vulpus" href="#" aria-disabled="true">Entrar na VULPUS</a><a class="botao" data-convite="sonhe" href="#" aria-disabled="true">Entrar no SONHE</a></div>
  </div>
</section>

<section class="secao">
  <div class="in">
    <div class="faixa aparece">
      <div><p class="rotulo">Parcerias</p><h2>A porta de entrada oficial para parcerias do ecossistema.</h2>
      <p>Servidores que querem divulgar e crescer junto com os nossos projetos pedem parceria pelo site, sem abrir tíquete. A equipe analisa, cadastra e acompanha.</p></div>
      <a class="botao ouro" href="/parcerias/">Pedir parceria</a>
    </div>
  </div>
</section>

<section class="secao escura">
  <div class="in">
    <p class="rotulo aparece">Novidades</p>
    <h2 class="aparece">O que mudou por aqui.</h2>
    <ul class="linha-tempo aparece" id="novidades"><li><strong>Carregando…</strong></li></ul>
  </div>
</section>
"""
    return molde("ANÚBIS · Organização matriz do ecossistema VULPUS e SONHE", "A ANÚBIS administra, conecta e coordena os projetos VULPUS e SONHE. Conheça o ecossistema e peça parceria.", corpo, scripts=("/js/cosmos.js",))


def pg_ecossistema() -> str:
    corpo = f"""
<section class="topo-pg">
  <div class="in">
    <p class="rotulo">Ecossistema</p>
    <h1>Como o sistema se organiza.</h1>
    <p class="lide">A ANÚBIS é o núcleo. VULPUS e SONHE orbitam ao redor dele: cada mundo com a sua atmosfera, todos sustentados pela mesma estrutura.</p>
  </div>
</section>

<section class="secao colada">
  <div class="in">
    <div class="orrery aparece">{cena('orrery')}</div>
    <div class="legenda-orrery"><span><i class="pt c-vulpus"></i>VULPUS</span><span><i class="pt c-sonhe"></i>SONHE</span><span><i class="pt c-ouro"></i>ANÚBIS, no centro</span><span class="vazio">Toque em um mundo para visitá-lo.</span></div>
    <p class="so-leitor">Diagrama: a ANÚBIS no centro e os projetos VULPUS e SONHE em órbita. Links: <a href="/projetos/vulpus/">VULPUS</a>, <a href="/projetos/sonhe/">SONHE</a>.</p>
  </div>
</section>

<section class="secao escura">
  <div class="in">
    <p class="rotulo aparece">Quem faz o quê</p>
    <h2 class="aparece">A divisão é simples.</h2>
    <p class="intro aparece"><strong>Atendimento cotidiano no projeto. Administração e disciplina na ANÚBIS.</strong> Ninguém precisa entrar na ANÚBIS para perguntar como um comando funciona.</p>
    <div class="grade g3">
      <div class="cartao aparece"><h3>☥ ANÚBIS</h3><span class="rotulo rot-bloco">Organização central</span>
        <ul class="lista"><li>Administração e gestão da equipe</li><li>Denúncias, cortes e recursos</li><li>Atendimento administrativo</li><li>Parcerias</li><li>Documentação, auditoria e decisões</li><li>Este site</li></ul></div>
      <div class="cartao aparece"><h3>🦊 VULPUS</h3><span class="rotulo rot-bloco">Comunidade e Minecraft</span>
        <ul class="lista"><li>Servidor de Minecraft e funcionalidades</li><li>Economia, clãs e eventos</li><li>Comunicação com os jogadores</li><li>Suporte simples, sugestões e dúvidas</li></ul></div>
      <div class="cartao aparece"><h3>🌙 SONHE</h3><span class="rotulo rot-bloco">Comunidade e narrativa</span>
        <ul class="lista"><li>Universo narrativo e exploração</li><li>Expedições e registros de campo</li><li>Servidor de Minecraft próprio</li><li>Suporte simples, sugestões e dúvidas</li></ul></div>
    </div>
  </div>
</section>

<section class="secao">
  <div class="in">
    <p class="rotulo aparece">Equipe compartilhada</p>
    <h2 class="aparece">Os mesmos cargos nos três servidores.</h2>
    <p class="intro aparece">Ser Helper, Staff, Header ou Administrador significa integrar a estrutura administrativa dos três servidores. As permissões seguem o nível do cargo; nem todo canal é aberto a todos.</p>
    <div class="grade g4">
      <div class="cartao aparece"><h3>Helper</h3><p>Recepção e atendimento, com acesso ao que a função exige.</p></div>
      <div class="cartao aparece"><h3>Staff</h3><p>Moderação e operações do dia a dia.</p></div>
      <div class="cartao aparece"><h3>Header</h3><p>Liderança operacional: supervisiona o atendimento e a moderação.</p></div>
      <div class="cartao aparece"><h3>Administração</h3><p>Decisões gerais, aprovações e gestão institucional.</p></div>
    </div>
  </div>
</section>

<section class="secao escura">
  <div class="in">
    <div class="faixa aparece"><div><p class="rotulo">Crescimento</p><h2>Feito para receber novos mundos.</h2>
      <p>A estrutura central não depende dos projetos de hoje. Um novo projeto entra na órbita sem reconstruir a administração.</p></div>
      <a class="botao" href="/parcerias/">Falar de parceria</a></div>
  </div>
</section>
"""
    return molde("Ecossistema · ANÚBIS", "Como a ANÚBIS, a organização matriz, se relaciona com os projetos VULPUS e SONHE e com a equipe compartilhada.", corpo, ativo="/ecossistema/", scripts=("/js/cosmos.js",))


def pg_projetos() -> str:
    corpo = f"""
<section class="topo-pg"><div class="in">
  <p class="rotulo">Projetos</p><h1>Mundos com identidade própria.</h1>
  <p class="lide">VULPUS e SONHE fazem parte do mesmo sistema, mas não se misturam. Cada um tem personalidade, comunidade e jeito de jogar.</p>
</div></section>
<section class="secao colada"><div class="in"><div class="grade g2">
  {mundo('vulpus', '🦊', 'VULPUS', 'Comunidade e servidor Minecraft', 'Uma comunidade de Minecraft Bedrock de atmosfera quente e medieval, guiada por raposas e pela mascote Kiza.', '/projetos/vulpus/')}
  {mundo('sonhe', '🌙', 'SONHE', 'Comunidade e universo narrativo', 'Um subúrbio onírico, nostálgico e misterioso, com expedições, registros de campo e a Madotsuki.', '/projetos/sonhe/')}
</div></div></section>
"""
    return molde("Projetos · ANÚBIS", "Conheça a VULPUS e o SONHE, os projetos do ecossistema ANÚBIS.", corpo, ativo="/projetos/")


def pg_vulpus() -> str:
    corpo = """
<section class="topo-pg"><div class="in">
  <a class="pertence" href="/ecossistema/">☥ Projeto do ecossistema ANÚBIS</a>
  <p class="rotulo">🦊 VULPUS</p><h1>Raposas, blocos e uma comunidade que se encontra.</h1>
  <p class="lide">A VULPUS é uma comunidade de Minecraft Bedrock de atmosfera quente e medieval. A mascote é a Kiza Misuchi, e o tema é o das raposas: as kitsune.</p>
  <div class="acoes"><a class="botao destaque" data-convite="vulpus" href="#" aria-disabled="true">Entrar na VULPUS</a><a class="botao" href="/parcerias/?projeto=vulpus">Ser parceiro da VULPUS</a></div>
</div></section>

<section class="secao"><div class="in"><div class="grade g2">
  <div class="cartao aparece"><h3>O que você encontra</h3><ul class="lista">
    <li>Servidor de Minecraft Bedrock da comunidade</li><li>Economia e loja</li><li>Clãs e negociações</li><li>Chat de voz por proximidade</li><li>Eventos e sorteios</li></ul></div>
  <div class="cartao aparece"><h3>No Discord</h3><ul class="lista">
    <li>Avisos, transparência e changelogs do Discord e do Minecraft</li><li>Chat, enquetes, mídias e bump</li><li>Espaço social: Instagram, publicações e apresentações</li><li>Ajuda: suporte, sugestões, feedbacks e dúvidas</li></ul></div>
</div></div></section>

<section class="secao escura"><div class="in">
  <p class="rotulo aparece">Kiza Misuchi</p><h2 class="aparece">A raposa que cuida da casa.</h2>
  <p class="intro aparece">A Kiza é a mascote da VULPUS e a voz que apresenta a comunidade. Ela cuida da casa da VULPUS; as parcerias do ecossistema, os tíquetes e a administração geral são da Solaris, a guardiã da ANÚBIS.</p>
  <div class="faixa aparece"><div><p class="rotulo">Parcerias</p><h2>Quer divulgar com a VULPUS?</h2><p>Peça parceria pelo site. A equipe da ANÚBIS analisa o pedido e acompanha tudo em um cadastro central.</p></div><a class="botao ouro" href="/parcerias/?projeto=vulpus">Pedir parceria</a></div>
</div></section>
"""
    return molde("VULPUS · ANÚBIS", "VULPUS: comunidade de Minecraft Bedrock de atmosfera quente e medieval, com a mascote Kiza. Projeto do ecossistema ANÚBIS.", corpo, ativo="/projetos/", classe="proj proj-vulpus")


def pg_sonhe() -> str:
    corpo = """
<section class="topo-pg"><div class="in">
  <a class="pertence" href="/ecossistema/">☥ Projeto do ecossistema ANÚBIS</a>
  <p class="rotulo">🌙 SONHE</p><h1>Um subúrbio onírico para explorar sem pressa.</h1>
  <p class="lide">O SONHE é uma comunidade com universo narrativo próprio: um lugar nostálgico, misterioso e um pouco estranho. A Madotsuki acompanha quem passa por lá.</p>
  <div class="acoes"><a class="botao destaque" data-convite="sonhe" href="#" aria-disabled="true">Entrar no SONHE</a><a class="botao" href="/parcerias/?projeto=sonhe">Ser parceiro do SONHE</a></div>
</div></section>

<section class="secao"><div class="in"><div class="grade g2">
  <div class="cartao aparece"><h3>O universo</h3><ul class="lista">
    <li>O Subúrbio: apresentações, trilha onírica, enquetes e eventos</li><li>Papo com a Madotsuki e o diário de sonhos</li><li>Jogos e estatísticas da comunidade</li><li>Salas de voz com identidade própria, como o Silêncio e a rádio onírica</li></ul></div>
  <div class="cartao aparece"><h3>Exploração</h3><ul class="lista">
    <li>Expedições: coordenadas, conflitos, trocas e relatórios de campo</li><li>Servidor de Minecraft com identidade própria</li><li>Arquivos: registros do universo, ocorrências técnicas e sugestões</li><li>Ajuda: suporte, sugestões, feedbacks e dúvidas</li></ul></div>
</div></div></section>

<section class="secao escura"><div class="in">
  <p class="rotulo aparece">Madotsuki</p><h2 class="aparece">Gentil, curiosa e reservada.</h2>
  <p class="intro aparece">A Madotsuki conversa com calma e lê os sonhos que as pessoas contam no diário. Ela não tem pressa, não força conversa e respeita o mistério do lugar.</p>
  <div class="faixa aparece"><div><p class="rotulo">Parcerias</p><h2>Quer divulgar com o SONHE?</h2><p>Peça parceria pelo site. A atmosfera do SONHE é preservada em toda divulgação.</p></div><a class="botao ouro" href="/parcerias/?projeto=sonhe">Pedir parceria</a></div>
</div></section>
"""
    return molde("SONHE · ANÚBIS", "SONHE: comunidade com universo narrativo onírico, nostálgico e misterioso. Projeto do ecossistema ANÚBIS.", corpo, ativo="/projetos/", classe="proj proj-sonhe")


def pg_parcerias() -> str:
    corpo = """
<section class="topo-pg"><div class="in">
  <p class="rotulo">Programa de parcerias</p><h1>Cresça junto com o ecossistema.</h1>
  <p class="lide">A ANÚBIS é a porta de entrada oficial para parcerias com a VULPUS, o SONHE e a própria organização. O pedido é feito aqui, sem abrir tíquete no Discord.</p>
  <div class="acoes"><a class="botao ouro" href="#pedido">Pedir parceria</a><a class="botao" href="#requisitos">Ver requisitos</a></div>
</div></section>

<section class="secao colada" id="modalidades"><div class="in">
  <p class="rotulo aparece">Modalidades</p><h2 class="aparece">Duas formas de colaborar.</h2>
  <div class="grade g2 mt34">
    <div class="cartao aparece"><span class="numero">Normal</span><h3>Parceria normal</h3>
      <p>Divulgação padronizada. A equipe cadastra o parceiro e organiza as informações para a divulgação institucional.</p>
      <ul class="lista"><li>Seu servidor registrado como parceiro</li><li>Mensagem oficial de apresentação do projeto escolhido, pronta para a sua equipe divulgar</li><li>Cada comunidade divulga a outra por conta própria</li><li>Sem divulgação recorrente: só a apresentação oficial</li></ul></div>
    <div class="cartao aparece"><span class="numero">Mega</span><h3>Mega parceria</h3>
      <p>Colaboração ampliada, com divulgações mais personalizadas, menções mútuas ocasionais e apresentação dos projetos do ecossistema no seu servidor.</p>
      <ul class="lista"><li>Tudo da parceria normal</li><li>Apresentação elaborada do projeto escolhido, publicada pela Solaris no canal que vocês definirem</li><li>Menções mútuas ocasionais</li><li>Possibilidade de destaque nesta página</li></ul></div>
  </div>
</div></section>

<section class="secao escura" id="requisitos"><div class="in">
  <p class="rotulo aparece">Requisitos</p><h2 class="aparece">Parceria boa é troca justa.</h2>
  <p class="intro aparece">A pontuação ajuda, mas <strong>quem decide é uma pessoa da equipe</strong>, nunca um automatismo.</p>
  <div class="grade g3">
    <div class="cartao aparece"><h3>Parceria normal</h3><ul class="lista"><li>Pelo menos <strong>50 membros</strong></li><li>Pelo menos <strong>14 dias</strong> de servidor</li></ul></div>
    <div class="cartao aparece"><h3>Mega parceria</h3><ul class="lista"><li>Pelo menos <strong>150 membros</strong></li><li>Pelo menos <strong>60 dias</strong> de servidor</li><li>Equipe ativa</li><li>Vagas limitadas: poucas mega parcerias ao mesmo tempo</li></ul></div>
    <div class="cartao aparece"><h3>Em ambas</h3><ul class="lista"><li>Convite permanente que não expira</li><li>Conteúdo em português (Brasil)</li><li>Manter o convite funcionando e avisar mudanças de rumo, nome ou dono</li></ul></div>
  </div>
  <div class="aviso aparece mt22"><strong>Fica de fora:</strong> conteúdo adulto, golpes, discurso de ódio, raids e servidores que não sejam em português (Brasil).</div>
</div></section>

<section class="secao"><div class="in">
  <p class="rotulo aparece">Como funciona</p><h2 class="aparece">Do pedido ao cadastro.</h2>
  <ol class="passos aparece mt34">
    <li><b>Pedido pelo site</b>Você preenche o formulário abaixo, escolhendo um ou mais projetos.</li>
    <li><b>Análise</b>A equipe confere convite, tamanho, idade do servidor e conteúdo.</li>
    <li><b>Resposta</b>A equipe fala com você pelo Discord: aprovação, pedido de mais informações ou recusa com o motivo.</li>
    <li><b>Cadastro e divulgação</b>O parceiro entra no cadastro central e a divulgação acontece pelos projetos escolhidos.</li>
  </ol>
</div></section>

<section class="secao escura" id="pedido"><div class="in estreito">
  <p class="rotulo aparece">Formulário</p><h2 class="aparece">Pedir parceria.</h2>
  <p class="intro aparece">Leva uns cinco minutos. Você pode escolher mais de um projeto.</p>
  <form id="form-parceria" class="formulario aparece" novalidate>
    <div class="campo"><label for="nome_servidor">Nome do servidor</label><input type="text" id="nome_servidor" name="nome_servidor" maxlength="80" autocomplete="off" required><p class="msg-erro" data-erro="nome_servidor"></p></div>
    <div class="campo"><label for="convite">Link de convite</label><input type="url" id="convite" name="convite" placeholder="https://discord.gg/seucodigo" maxlength="200" required><p class="dica">Use um convite permanente, que não expire.</p><p class="msg-erro" data-erro="convite"></p></div>
    <div class="grade g2 gap22">
      <div class="campo"><label for="responsavel">Nome do responsável</label><input type="text" id="responsavel" name="responsavel" maxlength="80" required><p class="msg-erro" data-erro="responsavel"></p></div>
      <div class="campo"><label for="discord">Seu usuário do Discord</label><input type="text" id="discord" name="discord" maxlength="64" placeholder="usuario" required><p class="dica">É por aqui que a equipe vai responder.</p><p class="msg-erro" data-erro="discord"></p></div>
    </div>
    <div class="campo"><label for="descricao">Descrição do servidor</label><textarea id="descricao" name="descricao" maxlength="1200" required></textarea><p class="dica">Tema, tamanho e o que acontece nele.</p><p class="msg-erro" data-erro="descricao"></p></div>
    <div class="grade gap22">
      <div class="campo"><label for="tipo_comunidade">Tipo de comunidade</label><select id="tipo_comunidade" name="tipo_comunidade" required><option value="">Escolha…</option><option value="minecraft">Minecraft</option><option value="jogos">Outros jogos</option><option value="anime">Anime e cultura pop</option><option value="arte">Arte e criação</option><option value="estudos">Estudos</option><option value="tecnologia">Tecnologia</option><option value="social">Social e conversa</option><option value="outro">Outro</option></select><p class="msg-erro" data-erro="tipo_comunidade"></p></div>
      <fieldset class="campo"><legend>Modalidade</legend>
        <p class="dica">Em dúvida? Comece pela <b>Normal</b>: dá para pedir a promoção para Mega depois, com a mesma análise. <a href="#modalidades">Ver a comparação completa</a>.</p>
        <div class="escolhas dois comparar">
          <label class="opcao"><input type="radio" name="modalidade" value="normal"><span><b>Normal</b><small>Divulgação padronizada</small>
            <em class="requisito">a partir de 50 membros e 14 dias</em>
            <ul class="mini"><li>Seu servidor entra como parceiro</li><li>Mensagem oficial pronta para cada equipe divulgar</li><li>Sem divulgação recorrente</li></ul></span></label>
          <label class="opcao"><input type="radio" name="modalidade" value="mega"><span><b>Mega</b><small>Colaboração ampliada</small>
            <em class="requisito">a partir de 150 membros, 60 dias e equipe ativa · vagas limitadas</em>
            <ul class="mini"><li>Tudo da Normal</li><li>Apresentação elaborada feita pela Solaris no seu canal</li><li>Menções mútuas ocasionais e chance de destaque</li></ul></span></label></div><p class="msg-erro" data-erro="modalidade"></p></fieldset>
    </div>
    <fieldset class="campo"><legend>Projetos que deseja divulgar</legend><div class="escolhas">
      <label class="opcao"><input type="checkbox" name="projetos" value="anubis"><span><b>☥ ANÚBIS</b><small>A organização</small></span></label>
      <label class="opcao vulpus"><input type="checkbox" name="projetos" value="vulpus"><span><b>🦊 VULPUS</b><small>Minecraft e comunidade</small></span></label>
      <label class="opcao sonhe"><input type="checkbox" name="projetos" value="sonhe"><span><b>🌙 SONHE</b><small>Universo narrativo</small></span></label></div><p class="msg-erro" data-erro="projetos"></p></fieldset>
    <div class="campo"><label for="motivo">Por que quer essa parceria?</label><textarea id="motivo" name="motivo" maxlength="1200" required></textarea><p class="msg-erro" data-erro="motivo"></p></div>
    <div class="campo"><label for="extra">Informações complementares <span class="vazio">(opcional)</span></label><textarea id="extra" name="extra" maxlength="1200"></textarea></div>
    <div class="escondido" aria-hidden="true"><label for="site_web">Não preencha este campo</label><input type="text" id="site_web" name="site_web" tabindex="-1" autocomplete="off"></div>
    <div class="campo"><label class="concordo"><input type="checkbox" name="concordo" id="concordo"><span>Li os requisitos acima e concordo com eles. Entendo que a decisão final é de uma pessoa da equipe.</span></label><p class="msg-erro" data-erro="concordo"></p></div>
    <div id="resultado-form" role="status" aria-live="polite"></div>
    <div><button class="botao ouro" type="submit" id="enviar-form">Enviar pedido</button></div>
  </form>
</div></section>

<section class="secao"><div class="in">
  <p class="rotulo aparece">Parceiros</p><h2 class="aparece">Quem já caminha com a gente.</h2>
  <div class="parceiros-vitrine aparece" id="parceiros"><span class="vazio">Carregando…</span></div>
</div></section>
"""
    return molde("Parcerias · ANÚBIS", "Peça parceria com a ANÚBIS, a VULPUS ou o SONHE pelo site oficial: modalidades, requisitos e formulário.", corpo, ativo="/parcerias/", scripts=("/js/parcerias.js",))


def pg_painel() -> str:
    corpo = """
<section class="topo-pg"><div class="in"><p class="rotulo">Área da equipe</p><h1>Painel administrativo</h1>
  <p class="lide">Parcerias, parceiros, campanhas e auditoria. O acesso é pelo Discord e depende do seu cargo na ANÚBIS.</p></div></section>
<section class="secao colada"><div class="in"><div id="app-painel"><p class="vazio">Carregando…</p></div></div></section>
"""
    return molde("Painel · ANÚBIS", "Área restrita da equipe da ANÚBIS.", corpo, scripts=("/js/painel.js",), extra_css=("/css/painel.css",))


def pg_404() -> str:
    corpo = """
<section class="hero curto">
  <div class="hero-txt"><p class="sobrenome">Erro 404</p><h1 class="h1-menor">Esta órbita não existe.</h1>
  <p class="lide">A página que você procura saiu do sistema ou nunca esteve nele.</p>
  <div class="acoes"><a class="botao ouro" href="/">Voltar ao início</a></div></div>
</section>
"""
    return molde("Página não encontrada · ANÚBIS", "Página não encontrada.", corpo)


PAGINAS = {"index.html": pg_inicio, "ecossistema/index.html": pg_ecossistema, "projetos/index.html": pg_projetos, "projetos/vulpus/index.html": pg_vulpus,
           "projetos/sonhe/index.html": pg_sonhe, "parcerias/index.html": pg_parcerias, "painel/index.html": pg_painel, "404.html": pg_404}


def main() -> None:
    for rel, fn in PAGINAS.items():
        alvo = PUB / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(fn(), encoding="utf-8")
    (PUB / "favicon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#05060b"/>' + MARCA.split("</defs>")[1].replace("</svg>", "") + "</svg>", encoding="utf-8")
    (PUB / "robots.txt").write_text("User-agent: *\nAllow: /\nDisallow: /painel/\nDisallow: /api/\n", encoding="utf-8")
    print("geradas:", ", ".join(PAGINAS))


if __name__ == "__main__":
    main()
