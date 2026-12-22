"""Robô do Rotlov: matéria nova no site vira carrossel no Instagram.

  python robo.py verificar   descobre se há matéria para publicar
  python robo.py gerar       desenha os slides (JPEG) e a legenda
  python robo.py publicar    envia ao Instagram

Nenhuma senha fica neste arquivo: o token vem do secret IG_TOKEN do GitHub.
"""
import datetime as dt, hashlib, html, io, json, os, re, shutil, sys, time
from html.parser import HTMLParser
from pathlib import Path
import requests

# ---------- ajustes ----------
FEED = os.environ.get("FEED_URL", "https://www.rotlov.com.br/feeds/posts/default")
API = os.environ.get("IG_API", "https://graph.facebook.com/v26.0")
CONTA_IG = "portalrotlov"  # só publica nesta conta, mesmo que a chave alcance outras
YT = os.environ.get("YT_BASE", "https://img.youtube.com/vi")
MAX_POR_DIA = 40          # teto de carrosséis em 24 h (o Instagram também tem o dele)
INICIO = "2026-12-22T01:55:00+00:00"   # matérias de antes da estreia do robô não são publicadas
IDADE_MAX_H = 48          # matéria mais velha que isso não é publicada
MAX_TENTATIVAS = 3
GUARDAR_DIAS = 30
# -----------------------------

RAIZ = Path(__file__).resolve().parent
ARTE = RAIZ / "arte"
ESTADO, PENDENTE = RAIZ / "estado.json", RAIZ / "pendente.json"
TOKEN = os.environ.get("IG_TOKEN", "").strip()
MODO = os.environ.get("MODO", "").strip() or "normal"   # normal | previa | publicar-ultima
Y = "#ffe600"
UA = {"User-Agent": "Mozilla/5.0 (robo-rotlov)"}
agora = lambda: dt.datetime.now(dt.timezone.utc)


def ler(p, padrao):
    return json.loads(p.read_text("utf8")) if p.exists() else padrao

def gravar(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf8")


# ---------- leitura da matéria ----------
class Extrator(HTMLParser):
    BLOCOS = {"p", "h2", "h3", "li", "blockquote", "div", "figcaption"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocos, self.imgs, self.videos = [], [], []
        self.tipo, self.buf, self.mudo = "p", [], 0

    def fecha(self):
        t = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        if t:
            self.blocos.append((self.tipo, t))
        self.buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.mudo += 1
        elif tag in self.BLOCOS:
            self.fecha()
            self.tipo = tag
        elif tag == "br":
            self.buf.append(" ")
        elif tag == "img" and (a.get("src") or "").startswith("http"):
            if a["src"] not in self.imgs and "youtube.com" not in a["src"] and "ytimg.com" not in a["src"]:
                self.imgs.append(a["src"])
        m = re.search(r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=|shorts/)|youtu\.be/)([\w-]{11})",
                      (a.get("src") or a.get("data-src") or "") if tag == "iframe" else (a.get("href") or "") if tag == "a" else "")
        if m and m[1] not in self.videos:
            self.videos.append(m[1])

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.mudo = max(0, self.mudo - 1)
        elif tag in self.BLOCOS:
            self.fecha()
            self.tipo = "p"

    def handle_data(self, d):
        if not self.mudo:
            self.buf.append(d)


CREDITO = re.compile(r"^(imagem|foto|cr[ée]dito|reprodu[çc][ãa]o|divulga[çc][ãa]o)\b.{0,80}$", re.I)
LIXO = re.compile(r"^(confira|veja|assista|fonte|via|leia (tamb[ée]m|mais)|saiba mais)\b.{0,60}$", re.I)
H2_GENERICO = re.compile(r"^(conclus[ãa]o|fontes?|introdu[çc][ãa]o|resumo|perguntas frequentes|faq|v[íi]deo|"
                         r"(confira|veja|assista|leia)\b.*)[:.!]?$", re.I)

PERGUNTA = re.compile(r"\?\s*$|^(o que|quando|como|quem|qual|quais|por ?qu[eê]|onde|de onde|quanto|existe|vale a pena)\b", re.I)


def frases(t):
    return [f.strip() for f in re.split(r"(?<=[.!?])\s+(?=[\"“A-ZÀ-Ý0-9])", t) if f.strip()]

def encurtar(t, n):
    if len(t) <= n:
        return t
    return t[:n].rsplit(" ", 1)[0].rstrip(" ,;:–—-") + "…"

def analisar(e):
    corpo = (e.get("content") or e.get("summary") or {}).get("$t", "")
    x = Extrator(); x.feed(corpo); x.close(); x.fecha()
    credito = next((t for _, t in x.blocos if CREDITO.match(t)), "")
    texto = [t for k, t in x.blocos if k in ("p", "div") and len(t) > 50 and not CREDITO.match(t) and not LIXO.match(t)]

    lead = ""
    for f in [f for p in texto[:2] for f in frases(p)]:
        if lead and (len(lead) > 140 or len(lead) + len(f) > 230):
            break
        lead = f"{lead} {f}".strip()
    lead = encurtar(lead, 260)

    # Resumo: cada subtítulo vira um tópico. Se ele for uma pergunta, entra a resposta (texto logo abaixo).
    topicos = []
    for i, (k, t) in enumerate(x.blocos):
        if k not in ("h2", "h3") or H2_GENERICO.match(t):
            continue
        if PERGUNTA.search(t):
            secao = []
            for k2, t2 in x.blocos[i + 1:]:
                if k2 in ("h2", "h3"):
                    break
                if k2 != "blockquote" and not CREDITO.match(t2) and not LIXO.match(t2):
                    secao += [f for f in frases(t2) if len(f) > 25 and not f.endswith("?") and f not in lead and f not in topicos]
            t = next((f for f in secao if len(f) <= 150), secao[0] if secao else "")
        if t:
            topicos.append(t.rstrip(".:"))
    if len(topicos) < 3:
        topicos = [t for k, t in x.blocos if k == "li" and 8 < len(t) < 160]
    if len(topicos) < 3:
        topicos = [f.rstrip(".") for t in texto[1:] for f in frases(t)[:1] if len(f) <= 110]
    topicos = [encurtar(t, 150) for t in topicos[:5]]

    cats = [c["term"] for c in e.get("category", [])]
    junto = " ".join(cats).lower()
    etiqueta = next((v for k, v in {"review": "Análise", "análise": "Análise", "analise": "Análise", "rumor": "Rumor",
                                    "vazamento": "Vazamento", "trailer": "Trailer"}.items() if k in junto), "Notícia")
    return dict(id=e["id"]["$t"], titulo=re.sub(r"\s+", " ", html.unescape(e["title"]["$t"])).strip(),
                publicado=e["published"]["$t"], etiqueta=etiqueta, lead=lead, credito=credito,
                topicos=topicos if len(topicos) >= 3 else [], imgs=x.imgs, video=(x.videos or [None])[0], cats=cats)

def ler_feed():
    r = requests.get(FEED, params={"alt": "json", "max-results": 50, "orderby": "published"}, headers=UA, timeout=40)
    r.raise_for_status()
    return r.json()["feed"].get("entry", [])


# ---------- escolha do que publicar ----------
def saida(v):
    print("tem =", v)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"tem={v}\n")

def escolher():
    entradas = ler_feed()
    if not entradas:
        return None
    estado = ler(ESTADO, None)
    if MODO == "previa":
        return entradas[0]
    if not TOKEN:
        print("Secret IG_TOKEN ainda não cadastrado: nada a fazer. Use o modo 'previa' para ver os slides.")
        return None
    if estado is None:
        # Primeira vez: o que já está no site não é publicado, só o que vier depois.
        estado = {"posts": {e["id"]["$t"]: {"status": "visto"} for e in entradas}}
        gravar(ESTADO, estado)
        print("Primeira execução: matérias atuais registradas como já vistas.")
    posts = estado["posts"]
    if MODO == "publicar-ultima":
        e = entradas[0]
        if posts.get(e["id"]["$t"], {}).get("status") == "publicado":
            print("A última matéria já foi publicada.")
            return None
        return e
    ontem = (agora() - dt.timedelta(hours=24)).isoformat()
    if sum(1 for p in posts.values() if p["status"] == "publicado" and p.get("quando", "") > ontem) >= MAX_POR_DIA:
        print("Limite diário atingido.")
        return None
    escolhida = None
    for e in reversed(entradas):          # da mais antiga para a mais nova
        i, p = e["id"]["$t"], posts.get(e["id"]["$t"])
        idade = agora() - dt.datetime.fromisoformat(e["published"]["$t"])
        antiga = dt.datetime.fromisoformat(e["published"]["$t"]) < dt.datetime.fromisoformat(INICIO)
        if p is None and (antiga or idade > dt.timedelta(hours=IDADE_MAX_H)):
            posts[i] = {"status": "visto"}
        elif p and p["status"] == "tentando" and p["tentativas"] >= MAX_TENTATIVAS:
            p["status"] = "falhou"
        elif escolhida is None and (p is None or p["status"] == "tentando"):
            escolhida = e
    gravar(ESTADO, estado)
    return escolhida


# ---------- desenho ----------
LIGA = {"para", "com", "em", "no", "na", "nos", "nas", "por", "de", "do", "da", "dos", "das", "que", "e", "ao", "à", "sobre", "entre"}

def destacar(t, tag="em"):
    """Pinta de amarelo o final do texto, começando depois de uma palavra de ligação."""
    p = t.split()
    if len(p) < 4:
        return html.escape(t)
    pos, soma, total = [], 0, len(t)
    for i, w in enumerate(p):
        pos.append(soma / total); soma += len(w) + 1
    faixa = [i for i in range(1, len(p)) if .45 <= pos[i] <= .78
             and not (i > 1 and p[i-1].lower() == "de" and p[i-2].isdigit())]   # não parte "22 de dezembro"
    corte = (next((i for i in faixa if p[i-1][-1] in ":!?–—"), None)
             or next((i for i in faixa if p[i-1].lower() in LIGA and p[i].lower() not in LIGA), None)
             or min(range(1, len(p)), key=lambda i: abs(pos[i] - .6)))
    return f"{html.escape(' '.join(p[:corte]))} <{tag}>{html.escape(' '.join(p[corte:]))}</{tag}>"

def destacar_lead(t):
    f = frases(t)
    return f"{html.escape(' '.join(f[:-1]))} <em>{html.escape(f[-1])}</em>" if len(f) > 1 else destacar(t)

def css():
    a = ARTE.as_uri()
    return f"""
@font-face{{font-family:Montserrat;src:url({a}/Montserrat.ttf);font-weight:100 900;font-style:normal}}
@font-face{{font-family:Montserrat;src:url({a}/Montserrat-Italic.ttf);font-weight:100 900;font-style:italic}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1080px;height:1350px;font-family:Montserrat,Arial,sans-serif;background:#000;color:#fff;position:relative;overflow:hidden}}
.strip{{position:absolute;left:0;bottom:0;width:1080px;height:190px;background:url({a}/strip_bot.png) no-repeat;z-index:1}}
.corner{{position:absolute;right:0;top:0;width:470px;height:300px;background:url({a}/corner_tr.png) no-repeat;z-index:1}}
.capa .corner{{-webkit-mask-image:linear-gradient(to right,transparent,#000 45%),linear-gradient(to top,transparent,#000 45%);-webkit-mask-composite:source-in}}
.logo{{position:absolute;top:50px;left:60px;z-index:5;font-weight:800;font-style:italic;font-size:42px;background:{Y};color:#000;padding:6px 20px;transform:skewX(-8deg)}}
.logo span{{display:inline-block;transform:skewX(8deg)}}
.foot{{position:absolute;left:60px;right:60px;bottom:150px;z-index:5;display:flex;justify-content:space-between;font-size:26px;font-weight:700;color:#aaa}}
.foot b{{color:{Y}}}
.tag{{display:inline-block;background:{Y};color:#000;font-weight:800;font-style:italic;font-size:30px;padding:6px 18px;text-transform:uppercase;transform:skewX(-8deg)}}
h1{{font-weight:800;font-style:italic;text-transform:uppercase;line-height:1.03;letter-spacing:-1px;overflow-wrap:break-word}}
em{{color:{Y}}} .lead em{{font-style:normal}}
.meio{{position:absolute;left:60px;right:60px;top:150px;bottom:230px;display:flex;flex-direction:column;justify-content:center}}
.foto{{background-size:cover;background-position:center;background-color:#1d1d1d}}
.fim{{background:{Y};color:#000}}
.fim .strip{{background-image:url({a}/inv_strip.png)}} .fim .corner{{background-image:url({a}/inv_corner.png)}}
.fim .logo{{background:#000;color:#fff}} .fim .foot{{bottom:235px;font-weight:800;color:#000}} .fim .foot b{{color:#000}}
"""

# Diminui a letra até o bloco caber na altura máxima (data-max).
AJUSTE = """()=>{for(const e of document.querySelectorAll('[data-max]')){
 let s=parseFloat(getComputedStyle(e).fontSize);
 while(e.scrollHeight>+e.dataset.max&&s>26){s-=2;e.style.fontSize=s+'px'}}}"""

def proporcao(uri):
    from PIL import Image
    from urllib.parse import unquote, urlparse
    with Image.open(unquote(urlparse(uri).path)) as im:
        return im.width / im.height

def fundo_capa(capa):
    deitada = capa and proporcao(capa) >= 1.3
    if deitada:      # foto inteira, sem cortar, com ela mesma desfocada atrás e o respingo por baixo
        alt = min(700, round(1080 / proporcao(capa)))
        fundo = (f'<div class=foto style="position:absolute;left:-60px;top:-60px;width:1200px;height:880px;background-image:url({capa});filter:blur(28px) brightness(.45)"></div>'
                 f'<div class=foto style="position:absolute;left:0;top:140px;width:1080px;height:{alt}px;z-index:2;background-image:url({capa})"></div>')
        inicio, meio = 140 + alt - 260, 2
    else:
        fundo = f'<div class=foto style="position:absolute;left:0;top:0;width:1080px;height:900px;background-image:url({capa})"></div>' if capa else ""
        inicio, meio = 300, 0
    return fundo + f"""<div style="position:absolute;left:0;right:0;top:0;height:220px;background:linear-gradient(to bottom,rgba(0,0,0,.55),rgba(0,0,0,0))"></div>
<div style="position:absolute;left:0;right:0;top:{inicio}px;height:{950-inicio}px;z-index:{meio};background:linear-gradient(to bottom,rgba(0,0,0,0) 0%,rgba(0,0,0,.6) 38%,rgba(0,0,0,.93) 70%,#000 100%)"></div>
"""

def montar(m, capa, extras, thumb):
    s = []
    s.append(("capa", fundo_capa(capa) + f"""<div style="position:absolute;left:60px;right:60px;bottom:215px;z-index:3"><span class=tag>{m['etiqueta']}</span>
<h1 data-max=390 style="font-size:74px;margin-top:22px;text-shadow:0 3px 20px rgba(0,0,0,.85)">{destacar(m['titulo'])}</h1></div>"""))
    if m["lead"]:
        s.append(("", f"""<div class=meio><div><span class=tag>O que rolou</span><div class=lead data-max=800 style="font-size:74px;font-weight:800;line-height:1.16;margin-top:40px;border-left:16px solid {Y};padding-left:36px">{destacar_lead(m['lead'])}</div></div></div>"""))
    if m["topicos"]:
        li = "".join(f'<li style="margin-bottom:.74em;padding-left:1em;text-indent:-1em"><b style="color:{Y}">&#9656;</b> {html.escape(t)}</li>' for t in m["topicos"])
        s.append(("", f"""<div class=meio><div><span class=tag>Resumo</span><h1 style="font-size:60px;margin:28px 0 44px">Entenda em <em>30 segundos</em></h1><ul data-max=740 style="list-style:none;font-size:46px;font-weight:700;line-height:1.22">{li}</ul></div></div>"""))
    if extras:
        n = len(extras)
        grade = {1: "grid-template:1fr/1fr", 2: "grid-template:1fr 1fr/1fr", 3: "grid-template:1.4fr 1fr/1fr 1fr"}[n]
        cel = "".join(f'<div class=foto style="background-image:url({u});{"grid-column:1/3" if n == 3 and i == 0 else ""}"></div>' for i, u in enumerate(extras))
        s.append(("", f'<div style="position:absolute;left:60px;right:60px;top:220px;bottom:210px;z-index:2;display:grid;{grade};gap:14px">{cel}</div>'))
    if thumb:
        s.append(("", f"""<div class=foto style="position:absolute;left:60px;right:60px;top:300px;height:540px;background-image:url({thumb})"></div>
<div style="position:absolute;left:50%;top:500px;margin-left:-70px;width:140px;height:140px;border-radius:50%;background:{Y};display:flex;align-items:center;justify-content:center;z-index:3"><div style="border-left:50px solid #000;border-top:32px solid transparent;border-bottom:32px solid transparent;margin-left:12px"></div></div>
<div style="position:absolute;left:60px;right:60px;top:890px"><h1 style="font-size:60px">Veja o <em>vídeo</em> completo<br>na matéria</h1></div>"""))
    s.append(FIM)
    return embrulhar(s)

FIM = ("fim", """<div style="position:absolute;left:60px;right:60px;top:380px"><h1 style="font-size:100px">Leia isso e <span style="background:#000;color:#fff;padding:0 14px">muito mais</span> em</h1>
<div style="display:inline-block;background:#000;color:#fff;font-size:76px;font-weight:800;font-style:italic;margin-top:34px;padding:6px 26px;letter-spacing:-1px;transform:skewX(-8deg)"><span style="display:inline-block;transform:skewX(8deg)">ROTLOV.COM.BR</span></div>
<div style="font-size:34px;font-weight:800;margin-top:50px">Siga @portalrotlov &bull; Comunidade no Discord</div></div>""")

def embrulhar(s):
    n = len(s)
    return [f"<!doctype html><html><head><meta charset=utf-8><style>{css()}</style></head><body class='{c}'><div class=corner></div>{b}"
            f"<div class=logo><span>ROTLOV</span></div><div class=foot><span>@portalrotlov</span><b>{'Deslize &rarr;' if i == 1 else f'{i}/{n}'}</b></div><div class=strip></div></body></html>"
            for i, (c, b) in enumerate(s, 1)]

FIM_GERAL = ("fim", FIM[1].replace("Leia isso e", "Tem"))

def baixar(url, tmp, larg_min=400):
    from PIL import Image
    try:
        r = requests.get(url, headers=UA, timeout=40)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)); im.load()
        if im.width < larg_min:
            return None
        im = im.convert("RGB"); im.thumbnail((2160, 2160))
        p = tmp / (hashlib.md5(url.encode()).hexdigest() + ".jpg")
        im.save(p, quality=95)
        return p.as_uri()
    except Exception as ex:
        print("Imagem ignorada:", type(ex).__name__)
        return None

GENERICAS = {"noticias", "notícias", "notícia", "indústria", "industria", "vídeos", "videos", "vídeo", "campeonatos", "geral", "destaque", "games", "jogos"}

def legenda(m):
    tags = []
    for c in ["rotlov"] + [c for c in m["cats"] if c.lower() not in GENERICAS] + ["games"]:
        h = "#" + re.sub(r"[^\w]", "", c.lower())
        if len(h) > 2 and h not in tags:
            tags.append(h)
    partes = [m["titulo"], m["lead"], "👉 Leia a matéria completa em rotlov.com.br", f"📷 {m['credito']}" if m["credito"] else "", " ".join(tags[:5])]
    return "\n\n".join(p for p in partes if p)[:2200]

def desenhar(paginas, destino, tmp):
    from playwright.sync_api import sync_playwright
    from PIL import Image
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for i, h in enumerate(paginas, 1):
            f = tmp / f"{i}.html"; f.write_text(h, "utf8")
            pg.goto(f.as_uri()); pg.evaluate("document.fonts.ready.then(()=>1)"); pg.evaluate(AJUSTE)
            Image.open(io.BytesIO(pg.screenshot())).convert("RGB").save(destino / f"{i}.jpg", quality=92)
        b.close()
    shutil.rmtree(tmp)

def gerar():
    e = escolher()
    if not e:
        return
    m = analisar(e)
    nome = agora().strftime("%Y%m%d") + "-" + hashlib.md5(m["id"].encode()).hexdigest()[:8]
    destino, tmp = RAIZ / "slides" / nome, RAIZ / ".tmp"
    for d in (destino, tmp):
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    fotos = [u for u in (baixar(i, tmp) for i in m["imgs"][:6]) if u]
    thumb = None
    if m["video"]:
        thumb = baixar(f"{YT}/{m['video']}/maxresdefault.jpg", tmp) or baixar(f"{YT}/{m['video']}/hqdefault.jpg", tmp)
    paginas = montar(m, fotos[0] if fotos else thumb, fotos[1:4], thumb)
    desenhar(paginas, destino, tmp)
    leg = legenda(m)
    (destino / "legenda.txt").write_text(leg, "utf8")
    print(f"{len(paginas)} slides: {m['titulo']}")
    if MODO == "previa":
        return
    gravar(PENDENTE, {"id": m["id"], "titulo": m["titulo"], "pasta": nome, "n": len(paginas), "legenda": leg})
    estado = ler(ESTADO, {"posts": {}})
    ant = estado["posts"].get(m["id"], {})
    estado["posts"][m["id"]] = {"status": "tentando", "tentativas": ant.get("tentativas", 0) + 1, "titulo": m["titulo"], "quando": agora().isoformat()}
    gravar(ESTADO, estado)
    corte = (agora() - dt.timedelta(days=GUARDAR_DIAS)).strftime("%Y%m%d")
    for d in (RAIZ / "slides").iterdir():
        if d.is_dir() and d.name[:8] < corte:
            shutil.rmtree(d)


# ---------- Instagram ----------
def ig(metodo, caminho, **dados):
    """Chama a API sem nunca deixar o token aparecer no registro."""
    try:
        r = requests.request(metodo, f"{API}/{caminho}", headers={"Authorization": f"Bearer {TOKEN}"}, timeout=90,
                             **({"json": dados} if metodo == "POST" else {"params": dados}))
        j = r.json()
    except (requests.RequestException, ValueError) as ex:
        raise SystemExit(f"Falha de conexão com o Instagram em {caminho.split('/')[-1]}: {type(ex).__name__}")
    if r.status_code >= 400 or "error" in j:
        er = j.get("error", {})
        er = er if isinstance(er, dict) else {"message": str(er)}
        raise SystemExit(f"Instagram recusou ({r.status_code}, código {er.get('code')}): {str(er.get('message')).replace(TOKEN, '***')}")
    return j

def esperar(cid):
    espera = float(os.environ.get("ESPERA", "5"))
    for _ in range(36):
        st = ig("GET", cid, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise SystemExit(f"O Instagram não processou uma imagem ({st}).")
        time.sleep(espera)
    raise SystemExit("O Instagram demorou demais para processar as imagens.")

def publicar():
    pend = ler(PENDENTE, None)
    if not pend or not TOKEN or not (RAIZ / "slides" / pend["pasta"]).is_dir():
        print("Nada para publicar.")
        return
    contas = ig("GET", "me/assigned_instagram_accounts", fields="id,username").get("data", [])
    conta = next((c["id"] for c in contas if c.get("username", "").lower() == CONTA_IG), None)
    if not conta:
        raise SystemExit(f"A chave não dá acesso ao @{CONTA_IG}. Gere outra escolhendo essa conta.")
    # Se uma tentativa anterior chegou a publicar, não repete.
    recentes = ig("GET", f"{conta}/media", fields="id,caption", limit=15).get("data", [])
    feito = next((r["id"] for r in recentes if (r.get("caption") or "").split("\n")[0].strip() == pend["titulo"]), None)
    if feito:
        print("Essa matéria já está no Instagram.")
    else:
        base = os.environ["URL_SLIDES"].rstrip("/") + "/" + pend["pasta"]
        filhos = []
        for i in range(1, pend["n"] + 1):
            filhos.append(ig("POST", f"{conta}/media", image_url=f"{base}/{i}.jpg", is_carousel_item=True)["id"])
        for f in filhos:
            esperar(f)
        car = ig("POST", f"{conta}/media", media_type="CAROUSEL", children=",".join(filhos), caption=pend["legenda"])["id"]
        esperar(car)
        feito = ig("POST", f"{conta}/media_publish", creation_id=car)["id"]
        print("Publicado em @" + CONTA_IG)
    estado = ler(ESTADO, {"posts": {}})
    estado["posts"][pend["id"]].update(status="publicado", media_id=feito, quando=agora().isoformat())
    gravar(ESTADO, estado)
    PENDENTE.unlink()


if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    if acao == "verificar":
        saida("sim" if escolher() else "nao")
    elif acao == "gerar":
        gerar()
    elif acao == "publicar":
        publicar()
    else:
        raise SystemExit(__doc__)
