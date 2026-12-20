"""Prepara le immagini dei cartelloni di VOX Oculandia per VRChat (lo lancia GitHub da solo a ogni caricamento).
evento/ = se c'e' almeno un'immagine, i cartelloni mostrano SOLO quelle.
immagini/ = pubblicita' normali, a rotazione.
Due file nome_v.jpg e nome_o.jpg sono la stessa pubblicita' disegnata nei due formati. Da sola, ogni immagine, di qualunque misura, diventa verticale (2:3) e orizzontale (2:1): se il formato non combacia si vede intera
su uno sfondo sfocato di se stessa. Esce una tavola unica per formato (VRChat: massimo 2048 px, una immagine ogni 5 s)."""
import json, os, re, shutil, subprocess, sys, time, urllib.request
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
try: from pillow_heif import register_heif_opener; register_heif_opener()          # foto dell'iPhone
except ImportError: pass

EXT = ('.jpg', '.jpeg', '.jfif', '.png', '.webp', '.gif', '.bmp', '.heic', '.heif', '.avif')
SITO = 'https://killdnoise.github.io/vox-cartelloni/'
MAX, PAD, SLOT, SEC = 12, 8, 8, 8
Image.MAX_IMAGE_PIXELS = 200_000_000
GRID = [(1, 1), (2, 1), (2, 2), (3, 2), (4, 3)]                     # colonne x righe della tavola
TAVOLE = {'v_pc': (2048, 2048, 2 / 3), 'v_quest': (1536, 1536, 2 / 3), 'o': (2048, 1024, 2.0)}


def quando(p):
    """data dell'ultimo caricamento (le piu' nuove per prime)"""
    try: return int(subprocess.run(['git', 'log', '-1', '--format=%ct', '--', p], capture_output=True, text=True).stdout.strip())
    except ValueError: return int(os.path.getmtime(p))


def leggi(*cartelle):
    """[(data, nome, immagine verticale, immagine orizzontale)]"""
    g = {}
    for cartella in cartelle:
        for p in sorted(os.path.join(d, f) for d, _, ff in os.walk(cartella) for f in ff):                # anche dentro le sottocartelle trascinate
            f = os.path.basename(p); nome, est = os.path.splitext(f); nome = re.sub(r'\s*\(\d+\)$', '', nome).strip() or f
            if est.lower() not in EXT:
                if f.upper() != 'LEGGIMI.TXT': print(f'::warning::{f}: formato non letto, usa JPG, PNG o WEBP')
                continue
            try:
                im = ImageOps.exif_transpose(Image.open(p)).convert('RGBA'); fondo = Image.new('RGBA', im.size, (8, 8, 14, 255)); im = Image.alpha_composite(fondo, im).convert('RGB')
            except Exception as e: print(f'::warning::{f}: immagine rovinata, saltata ({e})'); continue
            lato = nome[-1].lower() if nome[-2:].lower() in ('_v', '_o') else ''; x = g.setdefault((cartella, (nome[:-2] if lato else p).lower()), {}); x[lato or 'v'] = im; x['t'] = max(x.get('t', 0), quando(p))
            if not lato: x['o'] = im
    out = sorted(((-x['t'], os.path.basename(k[1]), x.get('v', x.get('o')), x.get('o', x.get('v'))) for k, x in g.items()), key=lambda a: a[:2])
    if len(out) > MAX: print(f"::warning::{len(out)} pubblicita': si usano le {MAX} piu' nuove")
    return out[:MAX]


def adatta(im, w, h, ratio, PAD=PAD):
    """im in una casella w x h che nel mondo avra' proporzione ratio (la casella puo' essere schiacciata)"""
    W = round(max(w, h * ratio)); H = round(W / ratio)                                              # alla misura della casella: una locandina sola resta nitida
    r = im.width / im.height; k = max(r / ratio, ratio / r)
    pieno = ImageOps.fit(im, (W, H), Image.LANCZOS)
    if k > 1.05:                                                       # formato diverso: intera, su se stessa sfocata
        pieno = ImageEnhance.Brightness(pieno.filter(ImageFilter.GaussianBlur(max(W, H) / 25.6))).enhance(0.45)
        dentro = ImageOps.contain(im, (W, H), Image.LANCZOS); pieno.paste(dentro, ((W - dentro.width) // 2, (H - dentro.height) // 2))
    iw, ih = w - 2 * PAD, h - 2 * PAD; q = pieno.resize((iw, ih), Image.LANCZOS); c = Image.new('RGB', (w, h))
    for dx, dy, box, sz in ((0, 0, (0, 0, 1, 1), (PAD, PAD)), (w - PAD, 0, (iw - 1, 0, iw, 1), (PAD, PAD)), (0, h - PAD, (0, ih - 1, 1, ih), (PAD, PAD)), (w - PAD, h - PAD, (iw - 1, ih - 1, iw, ih), (PAD, PAD)),
                            (PAD, 0, (0, 0, iw, 1), (iw, PAD)), (PAD, h - PAD, (0, ih - 1, iw, ih), (iw, PAD)), (0, PAD, (0, 0, 1, ih), (PAD, ih)), (w - PAD, PAD, (iw - 1, 0, iw, ih), (PAD, ih))):
        c.paste(q.crop(box).resize(sz), (dx, dy))                      # bordo ripetuto: da lontano le caselle non si sporcano a vicenda
    c.paste(q, (PAD, PAD)); return c


def tavola(ims, W, H, ratio, cols, rows):
    t = Image.new('RGB', (W, H)); cw, ch = W // cols, H // rows
    for i, im in enumerate(ims): t.paste(adatta(im, cw, ch, ratio, round(PAD * H / (1024 if ratio > 1 else 2048))), ((i % cols) * cw, (i // cols) * ch))   # casella 0 in alto a sinistra
    return t


def dal_sito(f, numero):
    """il file com'e' adesso sul sito (None se non c'e')"""
    try: return urllib.request.urlopen(f'{SITO}{f}?{numero}', timeout=30).read()
    except Exception: return None


def main(out, numero):
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out); ev = leggi('evento'); lista = ev or leggi('immagini')
    if not ev and [f for _, _, ff in os.walk('evento') for f in ff if f.upper() != 'LEGGIMI.TXT']: sys.exit("evento: c'e' un file ma nessuna immagine leggibile. Usa JPG, PNG o WEBP. I cartelloni restano com'erano.")
    for f in os.listdir('.'):
        if f.lower().endswith(EXT): print(f'::warning::{f} e\' fuori posto: mettila nella cartella evento oppure immagini')
    vecchio = dal_sito('cartelloni.json', numero); slot = (json.loads(vecchio)['slot'] + 1) % SLOT if vecchio else numero % SLOT      # posto nuovo: chi ha ancora l'elenco di prima trova le immagini di prima
    n = len(lista); cols, rows = next(g for g in GRID if g[0] * g[1] >= max(n, 1))
    for nome, (W, H, ratio) in TAVOLE.items():
        p = f'{out}/{nome}_{slot}.jpg'
        if n: tavola([x[3 if nome == 'o' else 2] for x in lista], W, H, ratio, cols, rows).save(p, quality=90, optimize=True)
        for s in range(SLOT):                                              # gli altri posti tengono le versioni di prima
            if s == slot and n: continue
            b = dal_sito(f'{nome}_{s}.jpg', numero) if vecchio else None
            if b: open(f'{out}/{nome}_{s}.jpg', 'wb').write(b)
            elif n: shutil.copy(p, f'{out}/{nome}_{s}.jpg')
    json.dump(dict(v=numero, slot=slot, n=n, cols=cols, rows=rows, sec=SEC, evento=bool(ev), nomi=[x[1] for x in lista]), open(f'{out}/cartelloni.json', 'w', encoding='utf-8'))
    stato = "EVENTO: si vedono solo le immagini della cartella evento" if ev else f"{n} pubblicit&agrave; a rotazione" if n else "nessuna immagine: si vedono quelle di serie"
    figure = f'<img src="v_pc_{slot}.jpg?{numero}"><img src="o_{slot}.jpg?{numero}">' if n else ''
    open(f'{out}/index.html', 'w', encoding='utf-8').write(f'''<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Cartelloni VOX Oculandia</title>
<style>body{{background:#0c0c14;color:#eee;font:16px system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}}img{{width:100%;border-radius:8px;margin:.4rem 0}}b{{color:#46e6ff}}</style>
<h1>Cartelloni VOX Oculandia</h1><p><b>{stato}</b></p><p>Aggiornamento n. {numero}, {time.strftime("%d/%m/%Y %H:%M", time.gmtime())} UTC. Chi entra adesso nel mondo vede queste; chi \u00e8 gi\u00e0 dentro entro circa 15 minuti.</p>{figure}</html>''')
    print(f'n.{numero}: {n} pubblicita, tavola {cols}x{rows}, evento={bool(ev)}')


if __name__ == '__main__': main(sys.argv[1], int(sys.argv[2]))
