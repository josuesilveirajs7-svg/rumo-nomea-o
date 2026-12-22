"""Baixa as leis do Planalto e grava leis/<id>.json, uma entrada por artigo.
Texto riscado (revogado) fica de fora. Se algo falhar, mantém o arquivo anterior."""
import datetime, json, os, re, sys, time, urllib.request
from html.parser import HTMLParser

B = 'https://www.planalto.gov.br/ccivil_03/'
# id, nome, caminho, mínimo de artigos esperado
LEIS = [
 ('cf88', 'Constituição Federal', 'constituicao/constituicao.htm', 250),
 ('l8112', 'Lei 8.112/90 – Servidor federal', 'leis/l8112cons.htm', 200),
 ('l8429', 'Lei 8.429/92 – Improbidade', 'leis/l8429.htm', 20),
 ('l9784', 'Lei 9.784/99 – Processo administrativo', 'leis/l9784.htm', 60),
 ('l14133', 'Lei 14.133/21 – Licitações', '_ato2019-2022/2021/lei/l14133.htm', 180),
 ('d1171', 'Decreto 1.171/94 – Ética', 'decreto/d1171.htm', 3),
 ('l8212', 'Lei 8.212/91 – Custeio da Seguridade', 'leis/l8212cons.htm', 90),
 ('l8213', 'Lei 8.213/91 – Benefícios do INSS', 'leis/l8213cons.htm', 140),
 ('l8080', 'Lei 8.080/90 – SUS', 'leis/l8080.htm', 50),
 ('l8142', 'Lei 8.142/90 – Participação no SUS', 'leis/l8142.htm', 6),
 ('l11350', 'Lei 11.350/06 – Agentes de saúde e endemias', '_ato2004-2006/2006/lei/l11350.htm', 20),
 ('l12527', 'Lei 12.527/11 – Acesso à Informação', '_ato2011-2014/2011/lei/l12527.htm', 40),
 ('l13709', 'Lei 13.709/18 – LGPD', '_ato2015-2018/2018/lei/l13709.htm', 60),
]
BLOCOS = {'p','div','br','tr','li','h1','h2','h3','h4','h5','h6','table','blockquote','center'}
VAZIAS = {'br','img','hr','meta','link','input'}

class Texto(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=True); s.out=[]; s.pilha=[]
    def handle_starttag(s, t, a):
        if t in BLOCOS: s.out.append('\n')
        if t in VAZIAS: return
        if t == 'p':  # <p> sem fechamento encerra o anterior
            for i in range(len(s.pilha)-1, -1, -1):
                if s.pilha[i][0] == 'p': del s.pilha[i:]; break
        estilo = (dict(a).get('style') or '').replace(' ', '').lower()
        s.pilha.append((t, t in ('strike','s','del','script','style','title') or 'line-through' in estilo))
    def handle_endtag(s, t):
        for i in range(len(s.pilha)-1, -1, -1):
            if s.pilha[i][0] == t: del s.pilha[i:]; break
        if t in BLOCOS: s.out.append('\n')
    def handle_data(s, d):
        if not any(x[1] for x in s.pilha): s.out.append(re.sub(r'\s+', ' ', d))

def artigos(html):
    p = Texto(); p.feed(html)
    linhas = [re.sub(r' +', ' ', l.replace('\xa0', ' ')).strip() for l in ''.join(p.out).split('\n')]
    arts, atual, ctx, adct, nome_titulo = [], None, {}, False, None
    niveis = ['LIVRO','TÍTULO','CAPÍTULO','SEÇÃO','SUBSEÇÃO']
    for l in filter(None, linhas):
        if re.match(r'ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS', l, re.I) and len(arts) > 100:
            adct, atual, ctx = True, None, {}; continue
        h = re.match(r'(LIVRO|T[IÍ]TULO|CAP[IÍ]TULO|SUBSEÇÃO|SEÇÃO|Seção|Subseção|Capítulo|Título)\s+[IVXLC]+(-[A-Z])?\b', l)
        if h and len(l) < 120:
            k = h.group(1).upper().replace('TITULO','TÍTULO').replace('CAPITULO','CAPÍTULO')
            ctx = {n:v for n,v in ctx.items() if niveis.index(n) < niveis.index(k)}
            ctx[k] = l; nome_titulo = k; atual = None; continue
        m = re.match(r'Art\s*\.?\s*(\d+(?:\.\d{3})*)\s*(?:º|°|o\b)?\s*(-\s?[A-Z]\b)?', l)
        if m:
            n = m.group(1).replace('.', '') + (m.group(2) or '').replace(' ', '')
            atual = {'n': n, 't': l, 'c': ' · '.join((['ADCT'] if adct else []) + list(ctx.values()))}
            arts.append(atual); nome_titulo = None; continue
        if nome_titulo and len(l) < 150:  # nome que vem na linha abaixo de TÍTULO/CAPÍTULO
            ctx[nome_titulo] += ' – ' + l; nome_titulo = None; continue
        if atual:
            if re.match(r'(Bras[ií]lia\s*,|Este texto n[ãa]o substitui)', l): atual = None; continue
            atual['t'] += '\n' + l
    return arts

def baixar(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'RumoVadeMecum/1.0 (+https://github.com/josuesilveirajs7-svg/rumo-nomea-o)'})
    for tent in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r: b = r.read()
            try: return b.decode('utf-8')
            except UnicodeDecodeError: return b.decode('cp1252', 'replace')
        except Exception as e:
            erro = e; time.sleep(5 * (tent + 1))
    raise erro

if __name__ == '__main__':
    os.makedirs('leis', exist_ok=True)
    falhas = []
    for ident, nome, caminho, minimo in LEIS:
        try:
            arts = artigos(baixar(B + caminho))
            if len(arts) < minimo: raise ValueError(f'só {len(arts)} artigos (esperado >= {minimo})')
            arq = f'leis/{ident}.json'
            if os.path.exists(arq) and json.load(open(arq, encoding='utf-8'))['artigos'] == arts:
                print('igual ', ident); continue
            json.dump({'nome':nome,'url':B+caminho,'baixado':datetime.date.today().isoformat(),'artigos':arts},
                      open(arq,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
            print('ok    ', ident, len(arts))
        except Exception as e:
            falhas.append(ident); print('FALHA ', ident, e)
        time.sleep(2)
    json.dump([{'id':i,'nome':n} for i,n,_,_ in LEIS if os.path.exists(f'leis/{i}.json')],
              open('leis/indice.json','w',encoding='utf-8'), ensure_ascii=False)
    sys.exit(1 if len(falhas) == len(LEIS) else 0)
