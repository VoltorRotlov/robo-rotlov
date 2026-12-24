"""Reels diário do Rotlov, ao meio-dia.

  seg, qua, sex, sáb  Fase Secreta  (histórias da fila.json)
  ter, qui, dom       Loading...        (a imagem de um jogo famoso aparece aos poucos)

  python reel.py gerar     monta o vídeo do dia
  python reel.py publicar  envia ao Instagram

Nenhuma senha fica neste arquivo: o token vem do secret IG_TOKEN do GitHub.
"""
import datetime as dt, html, json, os, random, re, shutil, subprocess, sys, time
import requests
import robo, extra

SEMANA = ["fase-secreta", "loading", "fase-secreta", "loading", "fase-secreta", "fase-secreta", "loading"]   # segunda a domingo
DIST = 30            # dias entre o Reels e o carrossel da mesma história
FPS = 30
UPLOAD = os.environ.get("IG_UPLOAD", "https://rupload.facebook.com/ig-api-upload/" + robo.API.rstrip("/").split("/")[-1])
PENDENTE = robo.RAIZ / "pendente-reel.json"
CONTAS = ("reels", "loading")

# Jogo de cada história, para achar a imagem. "@ano" evita remake e jogo de fã; "|" separa alternativas. Sem jogo aqui, entra a cena da nave em pixel art.
JOGOS = {
 "creeper": "Minecraft@2011", "gta-bug": "Grand Theft Auto@1997", "mario-segale": "Super Mario Bros.@1985", "mew": "Pokémon Red@1996|Pokémon Yellow@1998", "kirby": "Kirby's Dream Land@1992",
 "devil-may-cry": "Devil May Cry@2001", "popeye": "Donkey Kong@1981", "silent-hill": "Silent Hill@1999", "goldeneye": "GoldenEye 007@1997",
 "combos": "Street Fighter II@1991", "halo-lauren": "Halo 3@2007", "romero": "DOOM II@1994", "gant-bridge": "Grand Theft Auto: San Andreas@2004",
 "arkham": "Batman: Arkham Asylum@2009", "cow-level": "Diablo II@2000", "vice-city": "Grand Theft Auto: Vice City@2002", "houlihan": "The Legend of Zelda: A Link to the Past@1991",
 "reptile": "Mortal Kombat@1992", "notched-pickaxe": "The Elder Scrolls V: Skyrim@2011", "dog-ending": "Silent Hill 2@2001", "far-cry-4": "Far Cry 4@2014",
 "uncharted-crash": "Uncharted 4: A Thief's End@2016", "laura-cruz": "Tomb Raider@1996", "final-fantasy": "Final Fantasy@1987",
 "sweet-home": "Resident Evil@1996", "ac-persia": "Assassin's Creed@2007", "mk-van-damme": "Mortal Kombat@1992", "nba-jam": "NBA Jam@1993",
 "gene-sonic": "Sonic the Hedgehog@1991", "metroid-samus": "Metroid@1986", "bigode-mario": "Super Mario Bros.@1985", "bloco-moedas": "Super Mario Bros.@1985",
 "chain-chomp": "Super Mario Bros. 3@1988", "yoshi": "Super Mario World@1990", "tenis-sonic": "Sonic the Hedgehog@1991", "willie-wombat": "Crash Bandicoot@1996",
 "ff7-n64": "Final Fantasy VII@1997", "zelda-nome": "The Legend of Zelda@1986", "halo-nomes": "Halo: Combat Evolved@2001", "doom-nome": "DOOM@1993",
 "klobb": "GoldenEye 007@1997", "goldeneye-trilhos": "GoldenEye 007@1997", "rocket-jump": "Quake@1996", "tf2-spy": "Team Fortress 2@2007", "fat-man": "Fallout 3@2008",
 "reznor": "Super Mario World@1990", "jenova-chen": "Journey@2012", "startropics": "StarTropics@1990", "gt2-cheiro": "Gran Turismo 2@1999", "obama": "Burnout Paradise@2008",
 "king-kong": "Donkey Kong@1981", "little-mac": "Punch-Out!!@1987", "psycho-mantis": "Metal Gear Solid@1998",
 "the-end": "Metal Gear Solid 3: Snake Eater@2004", "guy-savage": "Metal Gear Solid 3: Snake Eater@2004", "coracao-gta4": "Grand Theft Auto IV@2008", "dead-space": "Dead Space@2008",
 "hadouken": "Mega Man X@1993", "ciri-cyberpunk": "The Witcher 3: Wild Hunt@2015", "day-tentacle": "Day of the Tentacle@1993", "bl2-minecraft": "Borderlands 2@2012",
 "fnv-geladeira": "Fallout: New Vegas@2010", "hl2-gritos": "Half-Life 2@2004", "wolf3d": "Wolfenstein: The New Order@2014", "re2-rebecca": "Resident Evil 2@1998", "gtav-thelma": "Grand Theft Auto V@2013",
 "uncharted3-jornal": "Uncharted 3: Drake's Deception@2011", "sotn-cd": "Castlevania: Symphony of the Night@1997", "nuketown": "Call of Duty: Black Ops II@2012",
 "witcher2-altair": "The Witcher 2: Assassins of Kings@2011", "ac3-peru": "Assassin's Creed III@2012", "hitman3-ovni": "Hitman 3@2021", "timesplitters": "Homefront: The Revolution@2016",
 "whimsyshire": "Diablo III@2012", "saints-coelho": "Saints Row 2@2008", "sonic-cd": "Sonic CD@1993", "dkc2-lixo": "Donkey Kong Country 2@1995",
 "brawl-codec": "Super Smash Bros. Brawl@2008", "cake-is-a-lie": "Portal@2007", "sala-gaben": "Half-Life@1998", "pinatas": "The Last of Us@2013", "noob-saibot": "Mortal Kombat II@1993",
 "sonic-3d-soco": "Sonic 3D Blast@1996", "lua-san-andreas": "Grand Theft Auto: San Andreas@2004", "jar-jar": "Star Wars: The Force Unleashed@2008", "halo4-conan": "Halo 4@2012",
 "jill-sandwich": "Dead Rising@2006", "metal-gear": "Metal Gear@1987", "ghosts-goblins": "Ghosts 'n Goblins@1985", "dragon-quest": "Dragon Quest@1986",
}


# ---------- escolha do dia ----------
limpo = extra.limpo

def imagens_do_jogo(alvos, tmp):
    """Até 4 imagens do jogo certo. Na dúvida devolve vazio: melhor a pixel art do que a imagem de outro jogo."""
    for alvo in filter(None, alvos.split("|")):
        nome, _, ano = alvo.partition("@")
        try:
            j = extra.achar(nome, int(ano))
        except (SystemExit, requests.RequestException, ValueError) as ex:
            print("Imagem não encontrada:", type(ex).__name__); return []
        if not j:
            print("Sem jogo certo para", alvo); continue
        print("Jogo escolhido:", j["name"], j["released"])
        urls = list(dict.fromkeys([j["background_image"]] + [s["image"] for s in j.get("short_screenshots") or [] if s.get("image")]))
        imgs = [u for u in (robo.baixar(x, tmp) for x in urls[:7]) if u and extra.clara(u)][:4]
        if imgs:
            return imgs
    return []

def historia_do_dia(estado):
    hoje = extra.hoje()
    fila, saiu, reels = robo.ler(robo.RAIZ / "fila.json", []), estado.get("fila", {}), estado.get("reels", {})
    tipos = [[p for p in fila if p["tipo"] == t] for t in ("Curiosidade", "Easter egg")]
    perto = {p["id"] for p in fila if p["id"] in saiu and (hoje - dt.date.fromisoformat(saiu[p["id"]])).days < DIST}
    for lista in tipos:              # as próximas do carrossel (uma por semana) também ficam de fora
        falta = [p for p in lista if p["id"] not in saiu] or sorted(lista, key=lambda p: saiu[p["id"]])
        perto |= {p["id"] for p in falta[:DIST // 7 + 1]}
    ordem = [p for par in zip(*tipos) for p in par] + [p for l in tipos for p in l[min(map(len, tipos)):]]
    livres = [p for p in ordem if p["id"] not in perto]
    jogo = lambda p: p.get("jogo", JOGOS.get(p["id"], "")).split("@")[0]
    ultimos = {jogo(p) for p in fila if p["id"] in sorted(reels, key=reels.get)[-4:]} - {""}
    livres = [p for p in livres if jogo(p) not in ultimos] or livres      # não repete o jogo dos 4 últimos vídeos
    novas = [p for p in livres if p["id"] not in reels]
    return novas[0] if novas else min(livres, key=lambda p: reels[p["id"]])

def cenas(p):
    """Divide a história em telas curtas. Cada palavra leva a marca de amarelo ou não."""
    def palavras(t):
        r = []
        for i, x in enumerate(t.split("*")):
            for w in x.split():
                if r and not re.search(r"\w", w):   # pontuação solta gruda na palavra anterior
                    r[-1] = (r[-1][0] + w, r[-1][1])
                else:
                    r.append((w, i % 2 == 1))
        return r
    telas = [palavras(p["capa"])]
    for parte in (p["historia"], p["mais"]):
        atual = []
        for w in palavras(parte):
            atual.append(w)
            if re.search(r"[.!?][”\"]?$", w[0]) and len(atual) >= 5:
                telas.append(atual); atual = []
        if atual:
            telas.append(atual) if len(atual) >= 5 or len(telas) == 1 else telas[-1].extend(atual)
    curtas = []
    for i, t in enumerate(telas):
        while i and len(t) > 17:     # frase comprida: corta na pausa mais perto do meio
            m = len(t) / 2
            pausas = [k + 1 for k, w in enumerate(t[:-1]) if re.search(r"[,;:]$", w[0]) and 4 <= k + 1 <= len(t) - 4]
            pausas = pausas or [k for k, w in enumerate(t) if w[0].lower() in ("e", "que", "para", "mas", "com", "quando", "porque") and 5 <= k <= len(t) - 5]
            if not pausas:
                break
            k = min(pausas, key=lambda k: abs(k - m))
            curtas.append(t[:k]); t = t[k:]
        curtas.append(t)
    return curtas

def spans(t):
    return " ".join(f'<span class="w{" am" if a else ""}">{html.escape(w)}</span>' for w, a in t)

def reel_segredo(estado, tmp):
    p = historia_do_dia(estado)
    estado["reels"] = {**estado.get("reels", {}), p["id"]: str(extra.hoje())}
    imgs, t, blocos, marcas = imagens_do_jogo(p.get("jogo", JOGOS.get(p["id"], "")), tmp), 0.0, "", []
    telas = cenas(p)
    for i, tela in enumerate(telas):
        dura = max(3.0 if i == 0 else 2.6, .9 + len(tela) * .31)
        blocos += f'<div class=t data-a={t:.2f} data-b={t+dura:.2f} data-max=530 style="top:400px">{spans(tela)}</div>'
        marcas.append(round(t, 2)); t += dura
    blocos += (f'<div class=t data-a={t:.2f} data-b=999 style="top:400px;font-size:112px">{spans([("Já", 0), ("sabia", 0), ("dessa?", 0), ("Comenta", 1), ("aí", 1)])}</div>'
               f'<div class=t data-a={t+.5:.2f} data-b=999 style="top:800px;font-size:48px;text-transform:none">{spans([("Siga", 0), ("@portalrotlov", 1)])}</div>')
    marcas.append(round(t, 2))
    teclas = p.get("teclas") or []
    pagina = SEGREDO.replace("%BLOCOS%", blocos).replace("%DADOS%", json.dumps({"dur": round(t + 2.8, 2), "marcas": marcas, "imgs": imgs, "teclas": teclas, "poder": marcas[max(1, len(marcas) // 2)]}))
    n = len(estado["reels"])
    leg = "\n\n".join([f"Fase Secreta: {p['capa']}".replace("*", ""), f"{p['historia']} {p['mais']}".replace("*", ""), "Você já sabia dessa? Conta aí. 👇",
                       "👉 Mais games em rotlov.com.br", f"📚 Fontes: {p['fontes']}" + ("\n📷 Imagens: RAWG" if imgs else ""), f"#rotlov {p['tags']} #games"])
    return pagina, leg, f"musica-{n % 3 + 1}.m4a", 1000

def reel_loading(estado, tmp):
    feitos = estado.get("loading", [])
    usados, series = {f[0] for f in feitos}, {" ".join(limpo(f[1]).split()[:2]) for f in feitos[-12:]}
    sorteio = random.Random(f"loading-{extra.hoje()}")
    for faixa in ((1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (11, 12, 13, 14, 15), (16, 17, 18, 19, 20), (21, 22, 23, 24, 25), (26, 27, 28, 29, 30)):     # do mais famoso para o menos: 200 jogos por faixa
        lista = [j for pg in faixa for j in extra.bons(extra.api("games", ordering="-added", metacritic="80,100", page_size=40, page=pg).get("results", []))
                 if str(j["id"]) not in usados and " ".join(limpo(j["name"]).split()[:2]) not in series and len(j["name"]) <= 45]
        sorteio.shuffle(lista)
        for j in lista[:15]:
            img = robo.baixar(j["background_image"], tmp, 800)
            if not img or not extra.clara(img):
                continue
            estado["loading"] = (feitos + [[str(j["id"]), j["name"]]])[-800:]     # 5 anos sem repetir
            n = estado["loadings"] = estado.get("loadings", 0) + 1
            nome = j["name"].split()
            corte = max(1, len(nome) // 2) if len(nome) > 1 else 0
            pagina = LOADING.replace("%NOME%", spans([(w, i >= corte) for i, w in enumerate(nome)])).replace("%IMG%", img)
            leg = "\n\n".join([f"Loading... #{n}: que jogo é esse?", "Comenta em quantos % você acertou. Sem roubar! 👇\nE marca aquele amigo que diz que conhece todos.",
                               "👉 Mais games em rotlov.com.br", "📷 Imagem: RAWG", "#rotlov #games #gamer #quejogoeesse #videogame"])
            return pagina, leg, "musica-loading.m4a", 3000
    return None


# ---------- vídeo ----------
def filmar(pagina, musica, destino, tmp):
    from playwright.sync_api import sync_playwright
    f, saida = tmp / "reel.html", destino / "reel.mp4"
    f.write_text(pagina.replace("%CSS%", CSS).replace("%JS%", JS).replace("%ARTE%", robo.ARTE.as_uri()), "utf8")
    with sync_playwright() as p:
        b = p.chromium.launch(); g = b.new_page(viewport={"width": 1080, "height": 1920})
        erros = []
        g.on("pageerror", lambda e: erros.append(str(e)))
        g.goto(f.as_uri())
        g.evaluate("Promise.all([document.fonts.load('800 20px M'),document.fonts.load('italic 800 20px M'),...[...document.images].map(i=>i.decode())]).then(()=>1)")
        g.evaluate("preparar()")
        dur = g.evaluate("dur")
        cmd = (["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i", "-", "-i", str(robo.RAIZ / musica), "-map", "0:v", "-map", "1:a",
                "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-af", f"afade=t=out:st={dur-.7:.2f}:d=0.7", "-t", f"{dur:.2f}"]
               + "-c:v libx264 -profile:v high -crf 19 -maxrate 12M -bufsize 24M -preset veryfast -g 60 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -b:a 128k -ar 44100 -movflags +faststart".split() + [str(saida)])
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(round(dur * FPS)):
            g.evaluate(f"seek({i / FPS})")
            ff.stdin.write(g.screenshot(type="jpeg", quality=92))
        ff.stdin.close()
        b.close()
        if ff.wait() or erros:
            raise SystemExit("O vídeo não foi montado: " + "; ".join(erros)[:300])
    return dur

def gerar():
    d, estado = extra.hoje(), robo.ler(robo.ESTADO, {"posts": {}})
    ident = f"reel-{d}"
    ant = estado["posts"].get(ident, {})
    if ant.get("status") == "publicado" and robo.MODO != "previa":
        print("O Reels de hoje já saiu."); return
    if ant.get("status") == "tentando":        # nova tentativa: volta a fila, para sair o mesmo vídeo
        for k in CONTAS + ("loadings",):
            estado.pop(k, None)
        estado.update(estado.get("antes_reel", {}))
    antes = {k: estado[k] for k in CONTAS + ("loadings",) if k in estado}
    tipo = os.environ.get("TIPO", "").strip()
    if tipo in ("", "automatico"):
        tipo = SEMANA[d.weekday()]
    pasta = f"{d:%Y%m%d}-reel"
    destino, tmp = robo.RAIZ / "slides" / pasta, robo.RAIZ / ".tmp"
    for p in (destino, tmp):
        shutil.rmtree(p, ignore_errors=True); p.mkdir(parents=True)
    post = None
    if tipo == "loading":
        try:
            post = reel_loading(estado, tmp)
        except (SystemExit, requests.RequestException, ValueError) as ex:
            print("Sem imagem para o Loading, vai um Fase Secreta:", type(ex).__name__)
    pagina, leg, musica, capa = post or reel_segredo(estado, tmp)
    dur = filmar(pagina, musica, destino, tmp)
    shutil.rmtree(tmp)
    (destino / "legenda.txt").write_text(leg, "utf8")
    titulo = leg.split("\n")[0]
    print(f"Reels de {dur:.0f} segundos: {titulo}")
    if robo.MODO == "previa":
        return
    robo.gravar(PENDENTE, {"id": ident, "titulo": titulo, "pasta": pasta, "legenda": leg, "capa": capa})
    estado["posts"][ident] = {"status": "tentando", "tentativas": ant.get("tentativas", 0) + 1, "titulo": titulo, "quando": robo.agora().isoformat()}
    estado["antes_reel"] = antes
    robo.gravar(robo.ESTADO, estado)


# ---------- Instagram ----------
def enviar(cid, arquivo):
    """Manda o vídeo direto para a Meta, sem deixar o token aparecer no registro."""
    dados = arquivo.read_bytes()
    try:
        r = requests.post(f"{UPLOAD}/{cid}", data=dados, timeout=300,
                          headers={"Authorization": f"OAuth {robo.TOKEN}", "offset": "0", "file_size": str(len(dados)), "Content-Type": "application/octet-stream"})
    except requests.RequestException as ex:
        raise SystemExit(f"Falha de conexão ao enviar o vídeo: {type(ex).__name__}")
    if r.status_code >= 400 or '"success":false' in r.text.replace(" ", ""):
        raise SystemExit(f"O Instagram recusou o vídeo ({r.status_code}): {r.text[:300].replace(robo.TOKEN, '***')}")

def esperar(cid):
    for _ in range(60):
        st = robo.ig("GET", cid, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise SystemExit(f"O Instagram não processou o vídeo: {st.get('status')}")
        time.sleep(float(os.environ.get("ESPERA", "10")))
    raise SystemExit("O Instagram demorou demais para processar o vídeo.")

def publicar():
    pend = robo.ler(PENDENTE, None)
    video = robo.RAIZ / "slides" / pend["pasta"] / "reel.mp4" if pend else None
    if not pend or not robo.TOKEN or not video.exists():
        print("Nada para publicar."); return
    contas = robo.ig("GET", "me/assigned_instagram_accounts", fields="id,username").get("data", [])
    conta = next((c["id"] for c in contas if c.get("username", "").lower() == robo.CONTA_IG), None)
    if not conta:
        raise SystemExit(f"A chave não dá acesso ao @{robo.CONTA_IG}.")
    recentes = robo.ig("GET", f"{conta}/media", fields="id,caption", limit=25).get("data", [])
    feito = next((r["id"] for r in recentes if (r.get("caption") or "").split("\n")[0].strip() == pend["titulo"]), None)
    if feito:
        print("Esse Reels já está no Instagram.")
    else:
        cid = robo.ig("POST", f"{conta}/media", media_type="REELS", upload_type="resumable", caption=pend["legenda"], share_to_feed=True, thumb_offset=pend["capa"])["id"]
        enviar(cid, video)
        esperar(cid)
        feito = robo.ig("POST", f"{conta}/media_publish", creation_id=cid)["id"]
        print("Reels publicado em @" + robo.CONTA_IG)
    estado = robo.ler(robo.ESTADO, {"posts": {}})
    estado["posts"].setdefault(pend["id"], {"titulo": pend["titulo"]}).update(status="publicado", media_id=feito, quando=robo.agora().isoformat())
    robo.gravar(robo.ESTADO, estado)
    PENDENTE.unlink()


# ---------- desenho das telas ----------
CSS = '''@font-face{font-family:M;src:url(%ARTE%/Montserrat.ttf);font-weight:100 900}
@font-face{font-family:M;src:url(%ARTE%/Montserrat-Italic.ttf);font-weight:100 900;font-style:italic}
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1920px;background:#000;color:#fff;font-family:M;overflow:hidden;position:relative}
.corner{position:absolute;right:0;top:0;width:470px;height:300px;background:url(%ARTE%/corner_tr.png)}
.strip{position:absolute;left:0;bottom:0;width:1080px;height:190px;background:url(%ARTE%/strip_bot.png)}
.logo,.tag{position:absolute;left:64px;background:#ffe600;color:#000;font-weight:800;font-style:italic;transform:skewX(-8deg)}
.logo{top:150px;font-size:46px;padding:6px 22px}.tag{font-size:38px;padding:8px 22px;text-transform:uppercase}
.t{position:absolute;left:64px;width:900px;font-weight:800;font-style:italic;text-transform:uppercase;line-height:1.05;letter-spacing:-1px;font-size:96px;text-shadow:0 0 18px #000,0 4px 10px #000}
.w{display:inline-block}.am{color:#ffe600}'''

JS = '''const Y='#ffe600',$=q=>document.querySelector(q);
const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)), out=x=>1-Math.pow(1-cl(x),3);
const back=x=>{x=cl(x);const c=1.9;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
const h=n=>{const s=Math.sin(n*127.1+3.7)*43758.5453;return s-Math.floor(s)};
function preparar(){document.querySelectorAll('[data-max]').forEach(e=>{let s=parseFloat(getComputedStyle(e).fontSize);
 while((e.scrollHeight>+e.dataset.max||e.scrollWidth>e.clientWidth)&&s>40){s-=2;e.style.fontSize=s+'px'}})}
function textos(t){document.querySelectorAll('[data-a]').forEach(e=>{
  const a=+e.dataset.a,b=+e.dataset.b;e.style.visibility=t>=a&&t<b?'visible':'hidden';
  if(t<a||t>=b)return; const sai=cl((t-(b-.18))/.18);e.style.opacity=1-(b<90?sai:0);
  e.querySelectorAll('.w').forEach((w,i)=>{const k=a==0?1:cl((t-a-i*.07)/.26);w.style.opacity=cl(k*3);w.style.transform=`translateY(${(1-back(k))*46}px)`})})}'''

SEGREDO = '''<!doctype html><meta charset=utf-8><style>%CSS%
#nave{position:absolute;left:0;top:0;width:1080px;height:1920px;image-rendering:pixelated}
#fundo{position:absolute;left:-60px;top:-60px;width:1200px;height:2040px;filter:blur(40px) brightness(.32);background-size:cover;background-position:center}
#foto{position:absolute;left:0;top:960px;width:1080px;height:720px;border-top:8px solid #ffe600}
#sombra{position:absolute;left:0;right:0;top:1500px;height:240px;background:linear-gradient(to bottom,rgba(0,0,0,0),#000)}
#k{position:absolute;left:64px;top:1010px;width:870px;display:flex;flex-wrap:wrap;gap:20px}
#k b{width:158px;height:158px;border:6px solid #ffe600;color:#ffe600;background:#000;font-size:84px;font-weight:800;display:flex;align-items:center;justify-content:center}</style>
<div id=cena></div><div class=corner></div><div class=strip></div><div class=logo>ROTLOV</div>
<div class=tag style="top:300px">Fase Secreta</div>%BLOCOS%<div id=k></div>
<script>%JS%
const DD=%DADOS%;window.dur=DD.dur;let cenario;
if(DD.imgs.length){ // imagem do jogo com movimento, trocando em pixels a cada frase
 $('#cena').innerHTML='<div id=fundo></div><canvas id=foto width=1080 height=720></canvas><div id=sombra></div>'+DD.imgs.map(u=>`<img src="${u}" hidden>`).join('');
 const g=$('#foto').getContext('2d'),s=document.createElement('canvas'),sg=s.getContext('2d');let ult=-1;
 cenario=t=>{let i=DD.marcas.length-1;while(DD.marcas[i]>t)i--;const n=i%DD.imgs.length,I=document.images[n],u=t-DD.marcas[i],prox=DD.marcas[i+1]??DD.dur,f=cl(u/(prox-DD.marcas[i]));
  if(n!=ult){$('#fundo').style.backgroundImage=`url(${DD.imgs[n]})`;ult=n}
  const e=Math.max(1080/I.naturalWidth,720/I.naturalHeight)*(i%2?1.2-.1*f:1.08+.1*f),w=1080/e,H=720/e,x=(I.naturalWidth-w)*(i%2?1-f*.7-.15:f*.7+.15),y=(I.naturalHeight-H)/2;
  const N=i&&u<.45?[12,24,48,90][Math.floor(u/.1125)]:0;g.imageSmoothingQuality='high';
  if(!N){g.imageSmoothingEnabled=true;g.drawImage(I,x,y,w,H,0,0,1080,720)}
  else{s.width=N;s.height=Math.round(N/1.5);sg.drawImage(I,x,y,w,H,0,0,s.width,s.height);g.imageSmoothingEnabled=false;g.drawImage(s,0,0,1080,720)}}
}else{
 $('#cena').innerHTML='<canvas id=nave width=180 height=320></canvas>';
 const g=$('#nave').getContext('2d'),R=(x,y,w,H,c)=>{g.fillStyle=c;g.fillRect(Math.round(x),Math.round(y),w,H)};
const spr=(m,x,y,p)=>m.forEach((l,j)=>[...l].forEach((c,i)=>p[c]&&R(x+i,y+j,1,1,p[c])));
const NAVE=['..aa..........','..abb.........','cccbbbb.......','.cbbbddbbb....','ccbbbdddbbbbb.','.cbbbbbbbbb...','cccaabbb......','..aaa.........'],PN={a:'#8a8f98',b:'#f2f2f2',c:'#ff7a1a',d:'#2fa8ff'};
const INI=['..rrrr..','.rrrrrr.','rrwrrwrr','rrrrrrrr','.r.rr.r.','r......r'],PI={r:'#e0364c',w:'#fff'};
const boom=(x,y,k,s=1)=>{if(k<0||k>1)return;for(let i=0;i<16;i++){const a=i/16*6.28+h(i+x),d=(5+13*h(i*3+y))*out(k)*s,z=k<.5?2:1;R(x+Math.cos(a)*d,y+Math.sin(a)*d,z,z,['#fff','#ffe600','#ff7a1a'][i%3])}};
const YS=t=>212+16*Math.sin(t*1.9)+6*Math.sin(t*4.3), X=26, P=DD.poder, MORRE=[1.9,3.7].map(x=>P-x).filter(x=>x>.3);
 cenario=t=>{R(0,0,180,320,'#04040c');
 for(let i=0;i<90;i++){const v=[8,20,44][i%3],x=((h(i)*180-t*v)%180+180)%180;R(x,h(i+99)*320,i%3==2?2:1,1,['#3a3a55','#8080a0','#ffffff'][i%3])}
 for(let x=0;x<181;x++){const u=x+t*30,a=9+5*Math.sin(u*.06)+3*Math.sin(u*.17);R(x,288-a,1,40,'#3b2a08');R(x,288-a,1,2,'#a07a10')}
 const p=t>=P, y=YS(t), m=MORRE.find(q=>t>=q&&t<q+.9);
 // inimigos: antes do código atiram sem parar, depois explodem no laser
 for(let k=0;k<60;k++){const t0=-2+k*.36,x=190-(t-t0)*70,ey=180+h(k*7)*78+5*Math.sin(t*3+k);if(x>190||x<-12)continue;
  const lim=75+h(k)*60,tm=t0+(190-lim)/70;
  if(tm>P){if(t>=tm){boom(x+(t-tm)*70+4,ey+3,(t-tm)/.45);continue}}
  spr(INI,x,ey,PI);
  if(!p)for(let j=0;j<3;j++){const tb=t-(t0+.4+j*.75);if(tb>0){const bx=190-(.4+j*.75)*70-tb*115,by=ey+3+(h(k+j)*30-15)*tb;if(bx>-3)R(bx,by,3,3,'#ff9db0')}}}
 if(m!==undefined)boom(X+7,YS(m)+4,(t-m)/.9,1.7);
 else{const pisca=MORRE.some(q=>t>q+.9&&t<q+1.5)&&Math.floor(t*14)%2;
  if(p){for(let i=0;i<3;i++){const yy=[y+4,y-17,y+25][i],xx=[X+14,X+2,X+2][i];const o=(t*260)%46;for(let x=xx-46+o;x<180;x+=46)if(x>xx-20)R(Math.max(xx,x),yy,28,i?1:2,i?'#7fe9ff':'#ffe600');
    if(i){R(xx-5,yy-2,6,5,'#ff7a1a');R(xx-4,yy-1,4,3,'#ffd23a')}}
   g.strokeStyle=Math.floor(t*10)%2?'#59d6ff':'#bdf2ff';g.lineWidth=1;g.beginPath();g.ellipse(X+7,y+4,13,10,0,0,7);g.stroke()}
  else{const o=(t%.45)*300;R(X+14+o,y+4,5,1,'#ffe600')}
  if(!pisca){spr(NAVE,X,y,PN);R(X-3-(Math.floor(t*20)%2)*2,y+3,4,2,'#ffe600')}}
 const f=t-P;if(f>0&&f<.35){g.globalAlpha=1-f/.35;R(0,0,180,320,'#fff');g.globalAlpha=1}
}
}
$('#k').innerHTML=DD.teclas.map(x=>`<b>${x}</b>`).join('');const TK=DD.marcas[DD.marcas.length-2],FK=DD.marcas[DD.marcas.length-1];
window.seek=t=>{textos(t);cenario(t);$('#k').style.visibility=DD.teclas.length&&t>=TK&&t<FK?'visible':'hidden';
 document.querySelectorAll('#k b').forEach((b,i)=>{const q=t-(TK+.4+i*.16),on=q>=0;b.style.background=on?Y:'#000';b.style.color=on?'#000':Y;b.style.transform=`scale(${on?1+.16*(1-cl(q/.2)):1})`})}
</script>'''

LOADING = '''<!doctype html><meta charset=utf-8><style>%CSS%
#q{position:absolute;left:60px;top:640px;width:960px;height:744px;border:8px solid #ffe600;overflow:hidden}
#q canvas{position:absolute;left:0;top:0;width:100%;height:100%}
#n{position:absolute;left:60px;top:1408px;width:270px;height:120px;background:#ffe600;color:#000;font-weight:800;font-style:italic;font-size:88px;display:flex;align-items:center;justify-content:center}
#b{position:absolute;left:350px;top:1408px;width:670px;height:120px;border:8px solid #ffe600;padding:10px;display:flex;gap:8px}#b i{flex:1;background:#ffe600}
#f{position:absolute;inset:0;background:#fff}</style>
<div class=corner></div><div class=strip></div><div class=logo>ROTLOV</div>
<div class=tag style="top:310px">Loading...</div>
<div class=t data-a=0 data-b=9.5 style="top:392px;font-size:104px;line-height:1.16"><span class="w">Que</span> <span class="w">jogo</span> <br> <span class="w am">é</span> <span class="w am">esse?</span></div>
<div class=t data-a=9.5 data-b=99 data-max=225 style="top:400px;font-size:92px">%NOME%</div>
<div id=q><canvas width=944 height=728></canvas></div><div id=n></div><div id=b><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
<div class=t data-a=0 data-b=7.8 style="top:1556px;font-size:44px;text-transform:none"><span class="w">Comenta</span> <span class="w">o</span> <span class="w">palpite</span> <span class="w">antes</span> <span class="w">do</span> <span class="w am">100%</span></div>
<div class=t data-a=7.8 data-b=9.5 style="top:1556px;font-size:44px;text-transform:none"><span class="w am">Travou</span> <span class="w am">no</span> <span class="w am">99%,</span> <span class="w am">claro...</span></div>
<div class=t data-a=9.9 data-b=99 style="top:1420px;font-size:62px"><span class="w">Acertou</span> <span class="w">em</span> <span class="w am">quantos</span> <span class="w am">%?</span></div>
<div id=f></div><img id=im src="%IMG%" hidden>
<script>%JS%

const I=$('#im'),c=$('#q canvas'),g=c.getContext('2d'),s=document.createElement('canvas'),sg=s.getContext('2d');
const F=9.5,KF=[[0,0],[.6,0],[1.5,12],[2.3,15],[3.5,34],[4.3,38],[5.4,61],[6,63],[7,84],[7.8,99],[99,99]];const pc=t=>{const i=KF.findIndex(k=>k[0]>t),a=KF[i-1],b=KF[i];return Math.floor(a[1]+(b[1]-a[1])*(t-a[0])/(b[0]-a[0]))},nv=p=>p<12?6:p<34?9:p<61?14:p<84?22:p<99?34:58;window.dur=14;
window.seek=t=>{textos(t);const p=pc(t),rev=t>=F,z=1.1-.1*cl(t/dur),e=Math.max(944/I.naturalWidth,728/I.naturalHeight)*z,w=944/e,H=728/e,x=(I.naturalWidth-w)/2,y=(I.naturalHeight-H)/2;
 g.imageSmoothingQuality='high';
 if(rev){g.imageSmoothingEnabled=true;g.drawImage(I,x,y,w,H,0,0,944,728)}
 else{const n=nv(p);s.width=n;s.height=Math.round(n*728/944);sg.imageSmoothingEnabled=true;sg.imageSmoothingQuality='high';sg.drawImage(I,x,y,w,H,0,0,s.width,s.height);g.imageSmoothingEnabled=false;g.drawImage(s,0,0,944,728)}
 $('#n').textContent=p+'%';$('#n').style.visibility=$('#b').style.visibility=rev?'hidden':'visible';
 document.querySelectorAll('#b i').forEach((e,i)=>e.style.opacity=i<Math.floor(p/100*16)?1:(p==99&&i==15?(Math.floor(t*5)%2?.7:.08):.08));
 $('#n').style.transform=p==99&&!rev?`translateX(${Math.sin(t*70)*3}px)`:'';
 $('#q').style.transform=rev?`scale(${1+.05*(1-out((t-F)/.4))})`:'';$('#f').style.opacity=rev?1-out((t-F)/.45):0;$('#f').style.visibility=rev&&t<F+.45?'visible':'hidden';
}</script>'''


if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    if acao == "gerar":
        gerar()
    elif acao == "publicar":
        publicar()
    else:
        raise SystemExit(__doc__)
