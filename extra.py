"""Post diário extra do Rotlov, às 18h.

  seg, qua, sex  nostalgia          ter  escolha só um      sáb  zerou ou largou?
  qui            curiosidade        dom  easter egg         (os dois vêm da fila.json)

  python extra.py gerar     monta o post do dia
  python extra.py publicar  envia ao Instagram
"""
import datetime as dt, html, os, random, shutil, sys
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
SEMANA = ["nostalgia", "escolha", "nostalgia", "curiosidade", "nostalgia", "zerou", "easter-egg"]   # segunda a domingo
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
    CONTAS = ("nostalgia", "escolhas", "zerou", "fila")
    if estado["posts"].get(ident, {}).get("status") == "tentando":
        for k in CONTAS:
            estado.pop(k, None)
        estado.update(estado.get("antes", {}))
    antes = {k: estado[k] for k in CONTAS if k in estado}
    tipo = os.environ.get("TIPO", "").strip()
    if tipo in ("", "automatico"):
        tipo = SEMANA[d.weekday()]
    pasta = f"{d:%Y%m%d}-extra"
    destino, tmp = robo.RAIZ / "slides" / pasta, robo.RAIZ / ".tmp"
    for p in (destino, tmp):
        shutil.rmtree(p, ignore_errors=True); p.mkdir(parents=True)
    post = {"escolha": lambda: post_escolha(estado, tmp), "zerou": lambda: post_zerou(estado, tmp), "curiosidade": lambda: post_fila("Curiosidade", estado),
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


if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    if acao == "gerar":
        gerar()
    elif acao == "publicar":
        robo.publicar()
    else:
        raise SystemExit(__doc__)
