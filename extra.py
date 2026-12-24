"""Post diário extra do Rotlov, às 18h.

  seg  nostalgia        ter  escolha só um     qua  inventário
  qui  curiosidade      sex  evolução e cutscene, uma semana cada
  sáb  zerou ou largou? dom  easter egg

  Listas: fila.json (curiosidade e easter egg), evolucao.txt e cutscene.txt. Quando uma acaba, recomeça pela mais antiga.

  python extra.py gerar     monta o post do dia
  python extra.py publicar  envia ao Instagram
"""
import datetime as dt, hashlib, html, os, random, re, shutil, sys, unicodedata
import requests
import robo
from robo import Y

RAWG = os.environ.get("RAWG_API", "https://api.rawg.io/api")
CHAVE = "27a6b11591cf431ca00ac2e58e396f92"   # chave pública, a mesma das páginas do site
ANOS_MIN = 5         # só jogos com pelo menos 5 anos
POPULAR = 400        # mínimo de pessoas com o jogo na lista da RAWG (evita jogo obscuro e data errada)
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
GENEROS = {"Action": "Ação", "Adventure": "Aventura", "Shooter": "Tiro", "Racing": "Corrida", "Sports": "Esporte", "Fighting": "Luta",
           "Strategy": "Estratégia", "Simulation": "Simulação", "Platformer": "Plataforma", "Puzzle": "Puzzle", "Casual": "Casual",
           "Massively Multiplayer": "MMO", "Family": "Família"}


def hoje():
    h = os.environ.get("HOJE")
    return dt.date.fromisoformat(h) if h else (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3)).date()

def api(caminho, **p):
    r = requests.get(f"{RAWG}/{caminho}", params={"key": CHAVE, **p}, headers=robo.UA, timeout=40)
    if r.status_code != 200:
        raise SystemExit(f"A RAWG respondeu {r.status_code}.")
    return r.json()

def jogo_do_dia(usados):
    """Jogo conhecido que faz aniversário hoje; se não houver, neste mês."""
    d = hoje()
    def buscar(faixas):
        jogos = api("games", dates=".".join(faixas), ordering="-added", page_size=40).get("results", [])
        return [j for j in jogos if j.get("released") and j.get("added", 0) >= POPULAR and j.get("background_image")
                and not j["released"].endswith("-01-01") and str(j["id"]) not in usados
                and (j.get("esrb_rating") or {}).get("slug") != "adults-only"]
    anos = [a for a in range(1985, d.year - ANOS_MIN + 1)]
    def nota(j):
        n = d.year - int(j["released"][:4])
        qualidade = 3 if (j.get("metacritic") or 0) >= 80 else 1
        return j["added"] * qualidade * (3 if n % 10 == 0 else 2 if n % 5 == 0 else 1)
    if not (d.month == 2 and d.day == 29):
        dia = buscar([f"{a}-{d:%m-%d},{a}-{d:%m-%d}" for a in anos])
        if dia:
            return max(dia, key=nota), True
    mes = buscar([f"{a}-{d:%m}-01,{a}-{d:%m}-28" for a in anos])
    return (max(mes, key=nota), False) if mes else (None, False)

def slides_nostalgia(j, det, outros, no_dia, capa):
    a, m, dia = map(int, j["released"].split("-"))
    n = hoje().year - a
    nome = html.escape(j["name"])
    quando = "hoje" if no_dia else "neste mês"
    s = [("capa", robo.fundo_capa(capa) + f"""<div style="position:absolute;left:60px;right:60px;bottom:215px;z-index:3"><span class=tag>Nostalgia</span>
<h1 data-max=390 style="font-size:84px;margin-top:22px;text-shadow:0 3px 20px rgba(0,0,0,.85)">{nome} <em>faz {n} anos {quando}</em></h1></div>""")]
    plats = [p["platform"]["name"] for p in j.get("platforms") or []]
    ficha = [("Lançamento", f"{dia}{'º' if dia == 1 else ''} de {MESES[m-1]} de {a}"),
             ("Estúdio", ", ".join(x["name"] for x in (det.get("developers") or [])[:2])),
             ("Gênero", ", ".join(GENEROS.get(x["name"], x["name"]) for x in (j.get("genres") or [])[:3])),
             ("Plataformas", ", ".join(plats[:5]) + (" e mais" if len(plats) > 5 else "")),
             ("Nota no Metacritic", str(j["metacritic"]) if j.get("metacritic") else "")]
    linhas = "".join(f'<div style="margin-bottom:.8em"><div style="color:{Y};font-size:.68em;font-weight:800;text-transform:uppercase;font-style:italic">{k}</div>{html.escape(v)}</div>' for k, v in ficha if v)
    s.append(("", f'<div class=meio><div><span class=tag>Ficha</span><h1 data-max=190 style="font-size:60px;margin:28px 0 40px">{nome}</h1><div data-max=640 style="font-size:46px;font-weight:700;line-height:1.2">{linhas}</div></div></div>'))
    if len(outros) >= 3:
        li = "".join(f'<li style="margin-bottom:.74em;padding-left:1em;text-indent:-1em"><b style="color:{Y}">&#9656;</b> {html.escape(o)}</li>' for o in outros[:5])
        s.append(("", f'<div class=meio><div><span class=tag>Túnel do tempo</span><h1 style="font-size:60px;margin:28px 0 44px">Também saíram <em>em {a}</em></h1><ul data-max=740 style="list-style:none;font-size:50px;font-weight:700;line-height:1.22">{li}</ul></div></div>'))
    s.append(("", f"""<div class=meio><div><span class=tag>Conta aí</span><h1 data-max=700 style="font-size:96px;margin-top:34px">Você jogou <em>{nome}</em> na época?</h1>
<div style="font-size:42px;font-weight:700;margin-top:44px">Comenta sua melhor lembrança e marca quem jogava com você.</div></div></div>"""))
    s.append(robo.FIM_GERAL)
    return robo.embrulhar(s)

# ---------- engajamento ----------
def _opcao(letra, texto):
    return (f'<div style="display:flex;align-items:center;gap:30px;margin-bottom:34px"><div style="flex:none;width:104px;height:104px;background:{Y};color:#000;font-weight:800;'
            f'font-style:italic;font-size:62px;display:flex;align-items:center;justify-content:center;transform:skewX(-8deg)">{letra}</div>'
            f'<div style="font-size:48px;font-weight:800;line-height:1.12">{html.escape(texto)}</div></div>')

def slides_escolha(tema, jogos):
    """jogos: 4 pares (nome, imagem)."""
    cel = "".join(f"""<div class=foto style="position:relative;overflow:hidden;background-image:url({img})">
<div style="position:absolute;left:0;right:0;bottom:0;height:75%;background:linear-gradient(to bottom,rgba(0,0,0,0),rgba(0,0,0,.92))"></div>
<div style="position:absolute;left:0;top:0;background:{Y};color:#000;font-weight:800;font-style:italic;font-size:54px;padding:4px 24px">{l}</div>
<div data-max=100 style="position:absolute;left:20px;right:20px;bottom:18px;font-weight:800;font-size:38px;line-height:1.08">{html.escape(n)}</div></div>""" for l, (n, img) in zip("ABCD", jogos))
    return robo.embrulhar([
        ("", f"""<div style="position:absolute;left:60px;right:60px;top:150px;z-index:3"><span class=tag>Escolha só um</span>
<h1 data-max=170 style="font-size:78px;margin-top:20px">{html.escape(tema)} <em>Só um fica</em></h1></div>
<div style="position:absolute;left:60px;right:60px;top:405px;bottom:215px;z-index:2;display:grid;grid-template:1fr 1fr/1fr 1fr;gap:14px">{cel}</div>"""),
        ("", f"""<div class=meio><div><span class=tag>Vota aí</span><h1 style="font-size:74px;margin:28px 0 48px">Os outros três <em>somem para sempre</em></h1>
{"".join(_opcao(l, n) for l, (n, _) in zip("ABCD", jogos))}<div style="font-size:42px;font-weight:700;margin-top:40px">Comenta a letra e defende sua escolha.</div></div></div>"""),
        robo.FIM_GERAL])

def slides_zerou(nome, img):
    n = html.escape(nome)
    return robo.embrulhar([
        ("capa", robo.fundo_capa(img) + f"""<div style="position:absolute;left:60px;right:60px;bottom:215px;z-index:3"><span class=tag>Seja sincero</span>
<h1 data-max=390 style="font-size:96px;margin-top:22px;text-shadow:0 3px 20px rgba(0,0,0,.85)">{n}: <em>zerou ou largou?</em></h1></div>"""),
        ("", f"""<div class=meio><div><span class=tag>Responde aí</span><h1 data-max=200 style="font-size:74px;margin:28px 0 56px">Qual é a sua com <em>{n}</em>?</h1>
{_opcao("A", "Zerei, com orgulho")}{_opcao("B", "Larguei no meio")}{_opcao("C", "Está no backlog até hoje")}{_opcao("D", "Nunca joguei")}
<div style="font-size:42px;font-weight:700;margin-top:44px">Comenta a letra. Se largou, conta em que parte.</div></div></div>"""),
        robo.FIM_GERAL])

# ---------- curiosidade e easter egg ----------
def _marca(t):
    """*texto* vira amarelo."""
    p = html.escape(t).split("*")
    return "".join(f"<em>{x}</em>" if i % 2 else x for i, x in enumerate(p))

def slides_fila(p):
    teclas = "".join(f'<div style="width:112px;height:112px;background:{Y};color:#000;font-weight:800;font-size:64px;display:flex;align-items:center;justify-content:center">{html.escape(k)}</div>' for k in p.get("teclas", []))
    grade = f'<div style="display:flex;flex-wrap:wrap;gap:16px;width:624px;margin-bottom:50px">{teclas}</div>' if teclas else ""
    texto = lambda t, extra="": f'{extra}<div class=lead data-max=700 style="font-size:62px;font-weight:800;line-height:1.18;border-left:16px solid {Y};padding-left:36px">{_marca(t)}</div>'
    letra = min(112, int(960 / (.78 * max(len(w.strip("*")) for w in p["capa"].split()))))   # palavra comprida não quebra
    return robo.embrulhar([
        ("", f'<div class=meio><div><span class=tag>{p["tipo"]}</span><h1 data-max=780 style="font-size:{letra}px;margin-top:34px">{_marca(p["capa"])}</h1></div></div>'),
        ("", f'<div class=meio><div><span class=tag>A história</span><div style="height:40px"></div>{texto(p["historia"])}</div></div>'),
        ("", f'<div class=meio><div><span class=tag>{p.get("titulo3", "E tem mais")}</span><div style="height:40px"></div>{texto(p["mais"], grade)}'
             f'<div style="font-size:26px;font-weight:700;color:#aaa;margin-top:40px">Fontes: {html.escape(p["fontes"])}</div></div></div>'),
        robo.FIM_GERAL])


# ---------- montagem do post do dia ----------
SEMANA = ["nostalgia", "escolha", "inventario", "curiosidade", "alterna", "zerou", "easter-egg"]   # segunda a domingo
TEMAS = [("Clássicos de 2004.", {"dates": "2004-01-02,2004-12-31"}), ("Jogos de corrida.", {"genres": "racing"}), ("Jogos de PS2.", {"platforms": 15}),
         ("Clássicos de 2007.", {"dates": "2007-01-02,2007-12-31"}), ("Jogos de luta.", {"genres": "fighting"}), ("Jogos de PS1.", {"platforms": 27}),
         ("Clássicos de 2011.", {"dates": "2011-01-02,2011-12-31"}), ("RPGs.", {"genres": "role-playing-games-rpg"}), ("Jogos de Super Nintendo.", {"platforms": 79}),
         ("Clássicos de 2013.", {"dates": "2013-01-02,2013-12-31"}), ("Jogos de plataforma.", {"genres": "platformer"}), ("Jogos de Nintendo 64.", {"platforms": 83}),
         ("Clássicos de 2009.", {"dates": "2009-01-02,2009-12-31"}), ("Jogos de tiro.", {"genres": "shooter"}), ("Jogos de Xbox 360.", {"platforms": 14}),
         ("Clássicos de 2015.", {"dates": "2015-01-02,2015-12-31"})]

def bons(jogos):
    return [j for j in jogos if j.get("background_image") and (j.get("esrb_rating") or {}).get("slug") != "adults-only"]

def classicos(n, **filtro):
    """Jogos populares e bem avaliados (80+ no Metacritic). Console antigo quase não tem nota: aí vale só a popularidade."""
    top = bons(api("games", ordering="-added", page_size=n, metacritic="80,100", **filtro).get("results", []))
    if len(top) < 8:
        ids = {j["id"] for j in top}
        top += [j for j in bons(api("games", ordering="-added", page_size=n, **filtro).get("results", [])) if j["id"] not in ids]
    return top

def post_nostalgia(estado, tmp):
    j, no_dia = jogo_do_dia(set(estado.get("nostalgia", [])))
    if not j:
        return None
    det, ano = api(f"games/{j['id']}"), j["released"][:4]
    outros = [o["name"] for o in classicos(8, dates=f"{ano}-01-02,{ano}-12-31") if o["id"] != j["id"]]
    estado["nostalgia"] = (estado.get("nostalgia", []) + [str(j["id"])])[-1500:]
    tag = "#" + "".join(c for c in j["name"].split(":")[0].lower() if c.isalnum())
    return (slides_nostalgia(j, det, outros, no_dia, robo.baixar(j["background_image"], tmp)),
            f"{j['name']} faz {hoje().year - int(ano)} anos {'hoje' if no_dia else 'neste mês'}!",
            "Você jogou na época? Comenta sua melhor lembrança e marca quem jogava com você. 👇", "📷 Imagem e dados: RAWG", f"#rotlov {tag} #nostalgia #games #retrogaming")

def post_escolha(estado, tmp):
    n = estado.get("escolhas", 0)
    tema, filtro = TEMAS[n % len(TEMAS)]
    sorteio, vistos, quatro = random.Random(str(hoje())), set(), []
    lista = classicos(20, **filtro)[:16]
    sorteio.shuffle(lista)
    for j in lista:                      # sem dois jogos da mesma série
        serie = " ".join(j["name"].lower().replace(":", "").split()[:2])
        if serie in vistos:
            continue
        img = robo.baixar(j["background_image"], tmp)
        if img:
            vistos.add(serie); quatro.append((j["name"], img))
        if len(quatro) == 4:
            break
    if len(quatro) < 4:
        return None
    estado["escolhas"] = n + 1
    nomes = "\n".join(f"{l}) {nome}" for l, (nome, _) in zip("ABCD", quatro))
    return (slides_escolha(tema, quatro), f"{tema} Só um fica: qual você salva?" + (f" #{n // len(TEMAS) + 1}" if n >= len(TEMAS) else ""),
            nomes + "\n\nComenta a letra e defende sua escolha. 👇", "📷 Imagens: RAWG", "#rotlov #games #gamer #videogame #escolhaum")

def post_zerou(estado, tmp):
    usados = set(estado.get("zerou", []))
    for pagina in range(1, 9):
        lista = [j for j in bons(api("games", ordering="-added", page_size=20, page=pagina, tags="story-rich").get("results", [])) if str(j["id"]) not in usados]
        random.Random(str(hoje())).shuffle(lista)
        for j in lista:
            img = robo.baixar(j["background_image"], tmp)
            if img:
                estado["zerou"] = estado.get("zerou", []) + [str(j["id"])]
                tag = "#" + "".join(c for c in j["name"].split(":")[0].lower() if c.isalnum())
                return (slides_zerou(j["name"], img), f"{j['name']}: zerou ou largou?",
                        "A) Zerei, com orgulho\nB) Larguei no meio\nC) Está no backlog até hoje\nD) Nunca joguei\n\nComenta a letra. Se largou, conta em que parte. 👇",
                        "📷 Imagem: RAWG", f"#rotlov {tag} #games #gamer #backlog")
    return None

# ---------- inventário, evolução e cutscene ----------
def limpo(t):
    t = unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t.replace("'", "")).strip()

def achar(nome, ano):
    """O jogo certo na RAWG: nome igual (ou começando igual), ano próximo e não obscuro, para não pegar jogo de fã nem remake."""
    alvo = limpo(nome)
    lista = [j for j in bons(api("games", search=nome, page_size=40).get("results", []))
             if j.get("released") and abs(int(j["released"][:4]) - ano) <= 2 and j.get("added", 0) >= 10]
    certos = [j for j in lista if limpo(re.sub(r"\(.*?\)", "", j["name"])) == alvo] or [j for j in lista if limpo(j["name"]).startswith(alvo + " ")]
    return max(certos, key=lambda j: j.get("added", 0)) if certos else None

def clara(uri):
    """Falso para imagem quase toda preta."""
    from PIL import Image
    from urllib.parse import unquote, urlparse
    with Image.open(unquote(urlparse(uri).path)) as im:
        h = im.convert("L").resize((64, 40)).histogram()
    return sum(h[:24]) / 2560 < .5 and sum(i * n for i, n in enumerate(h)) / 2560 >= 30

def imagem_do_jogo(nome, ano, tmp):
    j = achar(nome, ano)
    return robo.baixar(j["background_image"], tmp) if j else None

def linhas(arquivo):
    p = robo.RAIZ / arquivo
    return [l.strip() for l in p.read_text("utf8").splitlines() if l.strip() and not l.startswith("#")] if p.exists() else []

def ordem(arquivo, usados):
    """Primeiro as que nunca saíram, em ordem embaralhada fixa; depois as mais antigas."""
    ch = lambda l: hashlib.md5(l.encode()).hexdigest()[:10]
    return [(ch(l), l) for l in sorted(linhas(arquivo), key=lambda l: (usados.get(ch(l), ""), ch(l)))]

def post_unico(corpo, rodape):
    return [robo.embrulhar([("", corpo)])[0].replace("Deslize &rarr;", rodape)]

INVENTARIO = [("Mundo aberto", {"tags": "open-world"}), ("Jogos de 2021", {"dates": "2021-01-02,2021-12-31"}), ("Jogos de terror", {"tags": "survival-horror"}),
              ("Jogos de 2003", {"dates": "2003-01-02,2003-12-31"}), ("Jogos de esporte", {"genres": "sports"}), ("Jogos de 1998", {"dates": "1998-01-02,1998-12-31"}),
              ("Jogos de PS2", {"platforms": 15}), ("Jogos de 2018", {"dates": "2018-01-02,2018-12-31"}), ("Jogos de luta", {"genres": "fighting"}),
              ("Jogos de 2007", {"dates": "2007-01-02,2007-12-31"}), ("Jogos de PS1", {"platforms": 27}), ("Jogos de 2002", {"dates": "2002-01-02,2002-12-31"}),
              ("Jogos de PSP", {"platforms": 17}), ("Jogos de 2013", {"dates": "2013-01-02,2013-12-31"}), ("Jogos de plataforma", {"genres": "platformer"}),
              ("Jogos de 2008", {"dates": "2008-01-02,2008-12-31"}), ("Jogos de GameCube", {"platforms": 105}), ("Jogos de 2006", {"dates": "2006-01-02,2006-12-31"}),
              ("Jogos de furtividade", {"tags": "stealth"}), ("Jogos de 2012", {"dates": "2012-01-02,2012-12-31"}), ("Jogos de Xbox 360", {"platforms": 14}),
              ("Jogos de 2019", {"dates": "2019-01-02,2019-12-31"}), ("Jogos de tiro", {"genres": "shooter"}), ("Jogos de 2000", {"dates": "2000-01-02,2000-12-31"}),
              ("Jogos de Nintendo Switch", {"platforms": 7}), ("Jogos de 2004", {"dates": "2004-01-02,2004-12-31"}), ("Jogos de Game Boy Advance", {"platforms": 24}),
              ("Jogos de 1999", {"dates": "1999-01-02,1999-12-31"}), ("Jogos de Super Nintendo", {"platforms": 79}), ("Jogos de 2001", {"dates": "2001-01-02,2001-12-31"}),
              ("Jogos de Mega Drive", {"platforms": 167}), ("Jogos de 2011", {"dates": "2011-01-02,2011-12-31"}), ("RPGs", {"genres": "role-playing-games-rpg"}),
              ("Jogos de 2014", {"dates": "2014-01-02,2014-12-31"}), ("Jogos de PS4", {"platforms": 18}), ("Jogos de 2022", {"dates": "2022-01-02,2022-12-31"}),
              ("Jogos de corrida", {"genres": "racing"}), ("Jogos de 2009", {"dates": "2009-01-02,2009-12-31"}), ("Jogos de PS3", {"platforms": 16}),
              ("Jogos de 1997", {"dates": "1997-01-02,1997-12-31"}), ("Jogos de zumbi", {"tags": "zombies"}), ("Jogos de 2016", {"dates": "2016-01-02,2016-12-31"}),
              ("Jogos de Wii", {"platforms": 11}), ("Jogos de 2017", {"dates": "2017-01-02,2017-12-31"}), ("Clássicos do PC", {"platforms": 4, "dates": "1990-01-01,2009-12-31"}),
              ("Jogos de 2005", {"dates": "2005-01-02,2005-12-31"}), ("Jogos de Nintendo 64", {"platforms": 83}), ("Jogos de 2010", {"dates": "2010-01-02,2010-12-31"}),
              ("Jogos indie", {"genres": "indie"}), ("Jogos de 2020", {"dates": "2020-01-02,2020-12-31"}), ("Jogos de estratégia", {"genres": "strategy"}),
              ("Jogos de 2015", {"dates": "2015-01-02,2015-12-31"})]      # 52 temas: um ano sem repetir tema

def slides_inventario(tema, jogos):
    cel = "".join(f"""<div class=foto style="position:relative;border:5px solid {Y};background-image:url({i})"><div style="position:absolute;inset:0;background:linear-gradient(to bottom,rgba(0,0,0,0) 45%,rgba(0,0,0,.95))"></div>
<div style="position:absolute;right:12px;top:12px;width:44px;height:44px;border:5px solid {Y};background:rgba(0,0,0,.65)"></div>
<div style="position:absolute;left:14px;right:12px;bottom:10px;font-weight:800;font-size:{28 if len(n) <= 26 else 24}px;line-height:1.08">{html.escape(n)}</div></div>""" for n, i in jogos)
    niveis = "".join(f'<div style="flex:1;text-align:center;background:{c};color:{f};padding:9px 0"><div style="font-size:30px;font-weight:800;font-style:italic">{x}</div><div style="font-size:24px;font-weight:800;text-transform:uppercase">{n}</div></div>'
                     for x, n, c, f in (("0 a 3", "Noob", "#2b2b2b", "#fff"), ("4 a 6", "Player", "#5c5200", "#fff"), ("7 e 8", "Veterano", "#b3a100", "#000"), ("9", "Lenda", Y, "#000")))
    return post_unico(f"""<div style="position:absolute;left:60px;right:60px;top:138px;z-index:3"><span class=tag>Inventário</span>
<h1 data-max=130 style="font-size:62px;margin-top:16px">{html.escape(tema)}: <em>quantos você já jogou?</em></h1></div>
<div style="position:absolute;left:60px;right:60px;top:345px;height:705px;z-index:2;display:grid;grid-template:repeat(3,1fr)/repeat(3,1fr);gap:12px">{cel}</div>
<div style="position:absolute;left:60px;right:60px;top:1066px;z-index:3;display:flex;gap:8px">{niveis}</div>""", "Comenta seu nível")

def post_inventario(estado, tmp):
    inicio, recentes, temas = estado.get("inventarios", 0), estado.get("inv_jogos", []), estado.get("inv_temas", {})
    for n in range(inicio, inicio + 6):       # tema sem 9 jogos com imagem: tenta o próximo
        tema, filtro = INVENTARIO[n % len(INVENTARIO)]
        lista = [j for j in classicos(40, **filtro) if len(j["name"]) <= 34]
        # Os mais famosos primeiro. Vão para o fim os que já saíram neste tema e os das últimas 3 cartelas.
        ja = temas.get(tema, [])
        lista.sort(key=lambda j: (str(j["id"]) in ja, str(j["id"]) in recentes, -(j.get("added") or 0)))
        nove, series = [], set()
        for j in lista:
            serie = " ".join(limpo(j["name"]).split()[:2])
            img = None if serie in series else robo.baixar(j["background_image"], tmp)
            if img:
                series.add(serie); nove.append((j, img))
            if len(nove) == 9:
                break
        if len(nove) < 9:
            continue
        ids = [str(j["id"]) for j, _ in nove]
        estado["inventarios"], estado["inv_jogos"], estado["inv_temas"] = n + 1, (recentes + ids)[-27:], {**temas, tema: (ja + ids)[-45:]}
        random.Random(f"inv-{n}").shuffle(nove)
        volta = n // len(INVENTARIO) + 1
        nomes = "\n".join(f"▫️ {j['name']}" for j, _ in nove)
        return (slides_inventario(tema, [(j["name"], i) for j, i in nove]), f"Inventário: {tema}. Quantos você já jogou?" + (f" #{volta}" if volta > 1 else ""),
                nomes + "\n\n0 a 3: Noob\n4 a 6: Player\n7 e 8: Veterano\n9: Lenda\n\nComenta seu número e manda para aquele amigo que se acha. 👇", "📷 Imagens: RAWG", "#rotlov #games #gamer #videogame #retrogaming")
    return None

def slide_evolucao(ano, nome, img, texto, i, n):
    nome = html.escape(nome)
    quadro = (f'<div class=foto style="position:absolute;inset:0;background-image:url({img})"></div>' if img else
              f'<div style="position:absolute;inset:0;background:repeating-linear-gradient(45deg,#1c1c1c 0 26px,#262626 26px 52px);display:flex;align-items:center;justify-content:center;padding:40px 60px 90px;text-align:center"><h1 data-max=380 style="font-size:84px;color:#fff">{nome}</h1></div>')
    pontos = "".join(f'<div style="width:{34 if k == i else 20}px;height:{34 if k == i else 20}px;transform:skewX(-8deg);background:{Y if k <= i else "#444"}"></div>'
                     + ("" if k == n - 1 else f'<div style="flex:1;height:6px;background:{Y if k < i else "#444"}"></div>') for k in range(n))
    return ("", f"""<div style="position:absolute;left:60px;right:60px;top:138px"><span class=tag>Evolução</span></div>
<div style="position:absolute;left:60px;right:60px;top:215px;height:600px;z-index:2;border:6px solid {Y};overflow:hidden">{quadro}</div>
<div style="position:absolute;left:60px;top:735px;z-index:3;background:{Y};color:#000;font-weight:800;font-style:italic;font-size:120px;line-height:1;padding:10px 34px;transform:skewX(-8deg)">{ano}</div>
<div style="position:absolute;left:60px;right:60px;top:900px"><h1 data-max=112 style="font-size:58px">{nome}</h1><div style="font-size:38px;font-weight:700;margin-top:12px;color:#ddd">{texto}</div></div>
<div style="position:absolute;left:60px;right:60px;top:1110px;display:flex;align-items:center">{pontos}</div>""")

def post_evolucao(estado, tmp):
    usados = estado.get("evolucao", {})
    for ident, linha in ordem("evolucao.txt", usados)[:8]:     # série com pouca imagem: tenta a próxima
        serie, _, resto = linha.partition(": ")
        if re.match(r"^\D*: \d{4} ", resto):                    # nome da série com dois-pontos
            a, _, resto = resto.partition(": "); serie += ": " + a
        jogos = [(int(x.strip()[:4]), x.strip()[5:]) for x in resto.split(";")][:7]
        imgs = [imagem_do_jogo(nome, ano, tmp) for ano, nome in jogos]
        if sum(map(bool, imgs)) < max(3, round(len(jogos) * .6)):
            print("Poucas imagens de", serie); continue
        estado["evolucao"] = {**usados, ident: str(hoje())}
        s = [("capa", robo.fundo_capa(next(i for i in reversed(imgs) if i)) + f"""<div style="position:absolute;left:60px;right:60px;bottom:215px;z-index:3"><span class=tag>Evolução</span>
<h1 data-max=390 style="font-size:92px;margin-top:22px;text-shadow:0 3px 20px rgba(0,0,0,.85)">{html.escape(serie)}: <em>de {jogos[0][0]} a {jogos[-1][0]}</em></h1></div>""")]
        for i, ((ano, nome), img) in enumerate(zip(jogos, imgs)):
            d = ano - jogos[i - 1][0] if i else 0
            texto = "Primeira parada" if not i else "No mesmo ano" if not d else "1 ano depois" if d == 1 else f"{d} anos depois"
            s.append(slide_evolucao(ano, nome, img, texto, i, len(jogos)))
        s.append(("", """<div class=meio><div><span class=tag>Conta aí</span><h1 style="font-size:96px;margin-top:34px">Em qual deles <em>você começou?</em></h1><div style="font-size:42px;font-weight:700;margin-top:44px">Comenta o ano. E se faltou algum importante, diz qual.</div></div></div>"""))
        s.append(robo.FIM_GERAL)
        tag = "#" + limpo(serie.split(",")[0]).replace(" ", "")
        return (robo.embrulhar(s), f"Evolução: {serie}, de {jogos[0][0]} a {jogos[-1][0]}", "\n".join(f"{a}: {n}" for a, n in jogos) + "\n\nEm qual deles você começou? Comenta o ano. 👇", "📷 Imagens: RAWG",
                f"#rotlov {tag} #games #retrogaming #nostalgia")
    return None

def slides_cutscene(frase, quem, jogo, ano, img):
    return post_unico(f"""<style>.corner{{display:none}}</style><div class=foto style="position:absolute;left:0;top:0;width:1080px;height:900px;background-image:url({img})"></div>
<div style="position:absolute;left:0;right:0;top:0;height:230px;background:linear-gradient(to bottom,rgba(0,0,0,.7),rgba(0,0,0,0))"></div>
<div style="position:absolute;left:0;right:0;top:560px;height:345px;background:linear-gradient(to bottom,rgba(0,0,0,0),#000)"></div>
<div style="position:absolute;left:60px;top:138px;z-index:3"><span class=tag>Cutscene</span></div>
<div style="position:absolute;left:60px;right:60px;top:740px;height:380px;z-index:4;background:#000;border:8px solid {Y};box-shadow:0 0 0 8px #000,0 0 0 12px {Y}">
<div style="position:absolute;left:30px;top:-42px;background:{Y};color:#000;font-weight:800;font-style:italic;font-size:42px;padding:8px 26px;text-transform:uppercase">{html.escape(quem)}</div>
<div data-max=236 style="position:absolute;left:44px;right:44px;top:58px;font-weight:800;font-size:{56 if len(frase) > 34 else 78}px;line-height:1.16">{html.escape(frase)}</div>
<div style="position:absolute;left:44px;right:100px;bottom:22px;font-size:28px;font-weight:700;color:#bbb;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{html.escape(jogo)}, {ano}</div>
<div style="position:absolute;right:34px;bottom:24px;border-left:20px solid transparent;border-right:20px solid transparent;border-top:26px solid {Y}"></div></div>""", "Marca quem lembra")

def post_cutscene(estado, tmp):
    usados, ultimos = estado.get("cutscene", {}), estado.get("cut_jogos", [])
    fila = [(i, l) for i, l in ordem("cutscene.txt", usados)]
    fila = [x for x in fila if x[1].split("|")[2] not in ultimos][:12]
    for ident, linha in fila:
        frase, quem, alvo = linha.split("|")
        jogo, _, ano = alvo.partition("@")
        img = imagem_do_jogo(jogo, int(ano), tmp)
        if not img:
            print("Sem imagem de", jogo); continue
        estado["cutscene"], estado["cut_jogos"] = {**usados, ident: str(hoje())}, (ultimos + [alvo])[-5:]
        return (slides_cutscene(frase, quem, jogo, ano, img), f"“{frase}”", f"{quem}, em {jogo} ({ano}).\n\nLembra dessa cena? Marca quem jogou com você. 👇", "📷 Imagem: RAWG",
                "#rotlov #" + limpo(jogo.split(":")[0]).replace(" ", "") + " #games #gamer #cutscene")
    return None

def post_fila(tipo, estado):
    usados = estado.get("fila", {})      # id -> data em que saiu
    todos = [p for p in robo.ler(robo.RAIZ / "fila.json", []) if p["tipo"] == tipo]
    resta = [p for p in todos if p["id"] not in usados]
    if not resta:                        # deu a volta: repete a mais antiga (52 histórias = 1 ano)
        limite = str(hoje() - dt.timedelta(days=85))
        resta = sorted((p for p in todos if usados[p["id"]] < limite), key=lambda p: usados[p["id"]])
    if not resta:
        return None
    p = resta[0]
    estado["fila"] = {**usados, p["id"]: str(hoje())}
    return (slides_fila(p), p["capa"].replace("*", ""), f"{p['historia']} {p['mais']}".replace("*", "") + "\n\nVocê já sabia dessa? Conta aí. 👇",
            f"📚 Fontes: {p['fontes']}", f"#rotlov {p['tags']} #games")

def gerar():
    d = hoje()
    ident = f"extra-{d}"
    estado = robo.ler(robo.ESTADO, {"posts": {}})
    if estado["posts"].get(ident, {}).get("status") == "publicado" and robo.MODO != "previa":
        print("O post extra de hoje já saiu."); return
    # Nova tentativa no mesmo dia: volta a fila ao ponto anterior, para sair o mesmo post.
    CONTAS = ("nostalgia", "escolhas", "zerou", "fila", "inventarios", "inv_jogos", "inv_temas", "evolucao", "cutscene", "cut_jogos")
    if estado["posts"].get(ident, {}).get("status") == "tentando":
        for k in CONTAS:
            estado.pop(k, None)
        estado.update(estado.get("antes", {}))
    antes = {k: estado[k] for k in CONTAS if k in estado}
    tipo = os.environ.get("TIPO", "").strip()
    if tipo in ("", "automatico"):
        tipo = SEMANA[d.weekday()]
    if tipo == "alterna":
        tipo = ("evolucao", "cutscene")[d.toordinal() // 7 % 2]
    pasta = f"{d:%Y%m%d}-extra"
    destino, tmp = robo.RAIZ / "slides" / pasta, robo.RAIZ / ".tmp"
    for p in (destino, tmp):
        shutil.rmtree(p, ignore_errors=True); p.mkdir(parents=True)
    post = {"inventario": lambda: post_inventario(estado, tmp), "evolucao": lambda: post_evolucao(estado, tmp), "cutscene": lambda: post_cutscene(estado, tmp), "escolha": lambda: post_escolha(estado, tmp), "zerou": lambda: post_zerou(estado, tmp), "curiosidade": lambda: post_fila("Curiosidade", estado),
            "easter-egg": lambda: post_fila("Easter egg", estado), "nostalgia": lambda: None}[tipo]() or post_nostalgia(estado, tmp)
    if not post:
        shutil.rmtree(tmp); shutil.rmtree(destino)
        print("Nada para postar hoje."); return
    paginas, titulo, texto, credito, tags = post
    robo.desenhar(paginas, destino, tmp)
    leg = "\n\n".join([titulo, texto, "👉 Mais games em rotlov.com.br", credito, tags])
    (destino / "legenda.txt").write_text(leg, "utf8")
    print(f"{len(paginas)} slides ({tipo}): {titulo}")
    if robo.MODO == "previa":
        return
    robo.gravar(robo.PENDENTE, {"id": ident, "titulo": titulo, "pasta": pasta, "n": len(paginas), "legenda": leg})
    estado["posts"][ident] = {"status": "tentando", "tentativas": 1, "titulo": titulo, "quando": robo.agora().isoformat()}
    estado["antes"] = antes
    robo.gravar(robo.ESTADO, estado)

def publicar():
    """Post de uma imagem só sai como foto; o resto segue pelo carrossel do robo.py."""
    pend = robo.ler(robo.PENDENTE, None)
    if not pend or pend["n"] != 1 or not robo.TOKEN or not (robo.RAIZ / "slides" / pend["pasta"]).is_dir():
        return robo.publicar()
    contas = robo.ig("GET", "me/assigned_instagram_accounts", fields="id,username").get("data", [])
    conta = next((c["id"] for c in contas if c.get("username", "").lower() == robo.CONTA_IG), None)
    if not conta:
        raise SystemExit(f"A chave não dá acesso ao @{robo.CONTA_IG}.")
    recentes = robo.ig("GET", f"{conta}/media", fields="id,caption", limit=15).get("data", [])
    feito = next((r["id"] for r in recentes if (r.get("caption") or "").split("\n")[0].strip() == pend["titulo"]), None)
    if not feito:
        foto = robo.ig("POST", f"{conta}/media", image_url=f"{os.environ['URL_SLIDES'].rstrip('/')}/{pend['pasta']}/1.jpg", caption=pend["legenda"])["id"]
        robo.esperar(foto)
        feito = robo.ig("POST", f"{conta}/media_publish", creation_id=foto)["id"]
        print("Publicado em @" + robo.CONTA_IG)
    estado = robo.ler(robo.ESTADO, {"posts": {}})
    estado["posts"][pend["id"]].update(status="publicado", media_id=feito, quando=robo.agora().isoformat())
    robo.gravar(robo.ESTADO, estado)
    robo.PENDENTE.unlink()


if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    if acao == "gerar":
        gerar()
    elif acao == "publicar":
        publicar()
    else:
        raise SystemExit(__doc__)
