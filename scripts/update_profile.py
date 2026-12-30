"""Refresh public projects and contribution statistics with GitHub's APIs."""
import base64
import datetime as dt
import html
import json
import os
from pathlib import Path
import re
import urllib.request
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
OWNER = os.environ.get('PROFILE_OWNER', 'allancorreaz')
TOKEN = os.environ.get('GH_TOKEN', '')
START, END = '<!-- PROJECTS:START -->', '<!-- PROJECTS:END -->'
KNOWN = {
 'nexo-inteligencia-investigativa': ('NEXO — Inteligência Investigativa', 'Plataforma que coleta dados públicos oficiais do Brasil, preserva evidências com SHA-256 e gera alertas para revisão humana. 43.975 evidências de 15 fontes, 25.673 entidades e 65 alertas. Django, SQLite, GitHub Actions e Render, sem banco hospedado. Em desenvolvimento.'),
 'gestao-plataform-public': ('Gario ERP', 'ERP para o comércio: caixa, pedidos, estoque com WMS, financeiro, DRE e fiscal (NF-e, NFC-e e NFS-e). React, TypeScript, PostgreSQL com RLS e Supabase. Em desenvolvimento/homologação; repositório vitrine com documentação completa. Contato: contato@ctrl3.com.br'),
 'finder-tecnologia-site-public': ('Finder Soluções em TI — Site Institucional', 'Novo site multipágina da Finder Soluções em TI: home, serviços com exemplos práticos, sobre, blog de TI e cibersegurança e contato. HTML, CSS e JavaScript puros, zero dependências, SEO completo e cabeçalhos de segurança. Em desenvolvimento, aguardando aprovação interna: repositório público é a vitrine (documentação, fotos e arquitetura) e o código completo fica em repositório privado.'),
 'Nexora-AI': ('Nexora AI', 'Assistente local com Next.js, FastAPI e Ollama. Chat com histórico no navegador, respostas em Markdown, prévia de documentos e testes de API; recuperação documental com RAG planejada.'),
 'Nexora-AI-public': ('Nexora AI', 'Assistente local que responde com base em documentos e cita a fonte. Next.js, FastAPI, SQLite (FTS5) e Ollama; importa documentos em lote, aplica as permissões antes da busca e avisa quando não há fonte, em vez de inventar uma resposta. Em desenvolvimento.'),
 'Gestao-de-Implantacao': ('Centro de Controle da Implantação', 'Portal de acompanhamento de implantação de ERP, com tarefas, tickets, pendências, perfis de acesso, auditoria e exportação de relatórios.'),
 'AprovadosQuestoes': ('Aprovados Questões', 'Plataforma de estudos com filtros, simulados, cronômetro, autenticação e biblioteca de materiais públicos, integrada ao Cloudflare D1.'),
 'registro-operacional': ('Registro Operacional', 'Aplicação para operações portuárias com continuidade entre turnos, cálculo de indicadores, persistência de dados e relatórios em PDF.'),
 'apriscourbano': ('Aprisco Urbano', 'Site institucional com área administrativa para conteúdo, usuários, permissões e auditoria.'),
 'vendas-e-estoque': ('Controle de Vendas e Estoque', 'Aplicação com Next.js, TypeScript e Prisma para cadastro de produtos e clientes, registro de vendas e atualização de estoque.'),
 'Gario-garantias': ('Gario Garantias', 'Sistema interno em produção para gestão de garantias: lê planilhas do Google Drive em modo somente leitura e entrega indicadores, alertas, histórico de mudanças e acesso por loja. React, TypeScript, Node.js, SQLite e Docker; o repositório traz a documentação completa.'),
 'ValidadorXml': ('Validador de XML', 'Ferramenta em TypeScript para validar arquivos XML.'),
 'santscompany': ('Sants Company', 'Site institucional com portfólio, blog e formulário integrado à API Resend, com validação no servidor e mecanismos anti-spam.'),
 'financeiro-app': ('Financeiro App', 'Back-end em desenvolvimento com FastAPI e integração à Pluggy para sincronização financeira via Open Finance e webhooks.'),
 'barbershop-management-system': ('Gestão de Barbearia', 'Aplicação Django com gestão de clientes, serviços, atendimentos, estoque e movimentações de caixa.'),
 'Portif-lio': ('Portfólio pessoal', 'Apresentação profissional e seleção de projetos de desenvolvimento web.'),
 'fsw-barber': ('FSW Barber', 'Plataforma multiempresa de agendamento para barbearias: busca por proximidade, agenda por barbeiro, planos por assinatura, estoque de insumos e venda de produtos. Next.js, TypeScript, Prisma e PostgreSQL; integração de pagamento com Asaas em validação. Em desenvolvimento.'),
 'FWS-BarberShopService': ('FWS BarberShop Service', 'SaaS para barbearias. Documentação técnica em preparação.'),
}
# Projetos que aparecem abertos, nesta ordem (no máximo 14); os demais ficam em "Outros projetos e estudos".
FEATURED = ['nexo-inteligencia-investigativa', 'finder-tecnologia-site-public', 'gestao-plataform-public', 'Gario-garantias', 'fsw-barber', 'neuraw', 'Nexora-AI-public', 'santscompany', 'Portif-lio', 'ValidadorXml', 'Gestao-de-Implantacao', 'AprovadosQuestoes', 'registro-operacional', 'apriscourbano', 'vendas-e-estoque']
MAX_DESTAQUES = 14
# Usa sempre a descrição de KNOWN (ignora a descrição curta do GitHub).
PREFER_KNOWN = {'nexo-inteligencia-investigativa', 'gestao-plataform-public', 'finder-tecnologia-site-public', 'Gario-garantias', 'fsw-barber', 'Nexora-AI-public'}
# Foto exibida no card do projeto no README do perfil.
IMAGENS = {'nexo-inteligencia-investigativa': 'docs/img/nexo-visao-geral.png', 'finder-tecnologia-site-public': 'docs/img/finder-home.png'}
# Projetos sem repositório público (trabalhos para clientes), exibidos com link para o site.
EXTERNOS = {
 'neuraw': {'title': 'Neuraw', 'url': 'https://www.neuraw.com.br', 'language': 'Shopify · Liquid', 'description': 'Participação no desenvolvimento e na personalização de uma loja de suplementos na Shopify, com Liquid, HTML, CSS e JavaScript.'},
}

def api(path, payload=None, accept='application/vnd.github+json'):
    url = path if path.startswith('https://') else 'https://api.github.com' + path
    headers = {'Accept': accept, 'User-Agent': 'allan-profile-updater', 'X-GitHub-Api-Version': '2022-11-28'}
    if TOKEN:
        headers['Authorization'] = 'Bearer ' + TOKEN
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload else None, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

def repositories():
    result = []
    for page in range(1, 101):
        batch = api(f'/users/{OWNER}/repos?type=owner&sort=updated&per_page=100&page={page}')
        result.extend(batch)
        if len(batch) < 100:
            break
    return [r for r in result if not r.get('private') and not r.get('fork') and r['name'].lower() != OWNER.lower() and r.get('size', 0) > 0]

def plain(value):
    value = html.unescape(str(value or ''))
    return ' '.join(re.sub(r'<[^>]*>', '', value).split())[:350]

def description(repo):
    name = repo['name']
    if name in KNOWN and name in PREFER_KNOWN:
        return KNOWN[name][1]
    if repo.get('description'):
        return plain(repo['description'])
    if name in KNOWN:
        return KNOWN[name][1]
    try:
        data = api(f'/repos/{OWNER}/{quote(name)}/readme')
        text = base64.b64decode(data['content']).decode('utf-8')
        for block in re.split(r'\n\s*\n', text):
            block = block.strip()
            if not block or block.startswith(('#', '!', '[!', '<', '```', '|', '-', '>')):
                continue
            if 'create-next-app' in block or 'This is a [Next.js]' in block:
                continue
            return plain(re.sub(r'\[([^]]+)\]\([^)]+\)', r'\1', block).replace('*', ''))
    except (OSError, ValueError, KeyError, UnicodeError):
        pass
    language = repo.get('language')
    return f'Projeto em {language}. Consulte o repositório para acompanhar o desenvolvimento.' if language else 'Consulte o repositório para acompanhar o desenvolvimento.'

def card(repo):
    name = repo['name']
    title = KNOWN.get(name, (name.replace('-', ' '), ''))[0]
    url = repo['html_url']
    state = ' · Arquivado' if repo.get('archived') else ''
    language = (' · ' + repo['language']) if repo.get('language') else ''
    foto = f"\n\n![{title}]({IMAGENS[name]})" if name in IMAGENS else ''
    return f'''**[{title}]({url})**{language}{state}\n\n{html.escape(description(repo))}{foto}\n'''

def external_card(item):
    return f'''**[{item['title']}]({item['url']})** · {item['language']}\n\n{html.escape(item['description'])}\n'''

def projects(repos):
    lookup = {r['name']: r for r in repos}
    featured = [n for n in FEATURED if n in lookup or n in EXTERNOS][:MAX_DESTAQUES]
    other = sorted((r for r in repos if r['name'] not in featured), key=lambda r: r.get('pushed_at') or '', reverse=True)
    sections = []
    sections += [external_card(EXTERNOS[n]) if n in EXTERNOS else card(lookup[n]) for n in featured]
    if other:
        sections += ['<details>\n<summary>Outros projetos e estudos</summary>\n']
        sections += [card(r) for r in other]
        sections += ['</details>\n']
    sections += [f'[Todos os repositórios](https://github.com/{OWNER}?tab=repositories)\n']
    return '\n'.join(sections)

def update_projects(repos):
    path = ROOT / 'README.md'
    text = path.read_text()
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError('README precisa conter exatamente um par de marcadores PROJECTS.')
    before, tail = text.split(START)
    _, after = tail.split(END)
    path.write_text(before + START + '\n\n' + projects(repos) + '\n' + END + after)

def streaks(days):
    best = run = 0
    for day in days:
        run = run + 1 if day['contributionCount'] else 0
        best = max(best, run)
    active = days[:-1] if days and not days[-1]['contributionCount'] else days
    current = 0
    for day in reversed(active):
        if not day['contributionCount']:
            break
        current += 1
    return current, best

def statistics(repos):
    query = '''query($login:String!){user(login:$login){followers{totalCount} contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions contributionCalendar{totalContributions weeks{contributionDays{date contributionCount color}}}}}}'''
    result = api('/graphql', {'query': query, 'variables': {'login': OWNER}})
    if result.get('errors'):
        raise RuntimeError('GitHub GraphQL: ' + json.dumps(result['errors']))
    user = result['data']['user']
    collection = user['contributionsCollection']
    calendar = collection['contributionCalendar']
    weeks = calendar['weeks']
    days = [day for week in weeks for day in week['contributionDays']]
    current, best = streaks(days)
    stars = sum(r.get('stargazers_count', 0) for r in repos)
    values = [('Contribuições', calendar['totalContributions']), ('Commits elegíveis', collection['totalCommitContributions']), ('Sequência atual', f'{current} dias'), ('Maior sequência', f'{best} dias'), ('Repos. públicos próprios', len(repos)), ('Estrelas', stars), ('Seguidores', user['followers']['totalCount'])]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="370" viewBox="0 0 900 370" role="img" aria-labelledby="title desc">', '<title id="title">Atividade de Allan de Melo Correa no GitHub</title>', '<desc id="desc">Contribuições e commits elegíveis dos últimos 12 meses. Sequências medidas nesta janela; repositórios, estrelas e seguidores são totais atuais públicos.</desc>', '<rect width="899" height="369" x=".5" y=".5" rx="12" fill="#0d1117" stroke="#30363d"/>', '<g font-family="Arial,sans-serif" fill="#e6edf3">', '<text x="28" y="36" font-size="20" font-weight="700">Atividade no GitHub</text>', '<text x="28" y="60" font-size="12" fill="#9da7b3">Últimos 12 meses</text>']
    for i, (label, value) in enumerate(values):
        x, y = 28 + (i % 4) * 215, 96 + (i // 4) * 65
        svg += [f'<text x="{x}" y="{y}" font-size="11" fill="#9da7b3">{label}</text>', f'<text x="{x}" y="{y+27}" font-size="24" font-weight="700">{value}</text>']
    for col, week in enumerate(weeks):
        for day in week['contributionDays']:
            row = (dt.date.fromisoformat(day['date']).weekday() + 1) % 7
            color = day['color'] if re.fullmatch(r'#[0-9a-fA-F]{6}', day['color']) else '#161b22'
            color = {'#9be9a8': '#0e4429', '#40c463': '#006d32', '#30a14e': '#26a641', '#216e39': '#39d353', '#ebedf0': '#161b22'}.get(color.lower(), color)
            svg.append(f'<rect x="{28+col*16}" y="{220+row*15}" width="12" height="12" rx="2" fill="{color}"><title>{day["date"]}: {day["contributionCount"]} contribuições</title></rect>')
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%d/%m/%Y %H:%M UTC')
    svg += [f'<text x="28" y="349" font-size="11" fill="#9da7b3">Atualizado em {stamp}</text>', '</g></svg>']
    dest = ROOT / 'profile'
    dest.mkdir(exist_ok=True)
    (dest / 'activity.svg').write_text('\n'.join(svg))

def main():
    repos = repositories()
    # Fetch statistics first: an API error must not silently publish zero counters.
    statistics(repos)
    update_projects(repos)
    print(f'Perfil atualizado: {len(repos)} repositórios públicos próprios.')

if __name__ == '__main__':
    main()
