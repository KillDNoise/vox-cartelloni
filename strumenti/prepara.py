"""Prepara le immagini dei cartelloni per VRChat (lo lancia GitHub da solo a ogni caricamento).
evento/ = se c'e' almeno un'immagine, i cartelloni dei due mondi mostrano SOLO quelle.
immagini/ = pubblicita' per tutti e due i mondi; solo-vox-hall/ e solo-vox-oculandia/ = per un mondo solo.
Due file nome_v.jpg e nome_o.jpg sono la stessa pubblicita' disegnata nei due formati. Da sola, ogni immagine, di qualunque misura, diventa verticale (2:3) e orizzontale (2:1): se il formato non combacia si vede intera
su uno sfondo sfocato di se stessa. Esce una tavola unica per formato (VRChat: massimo 2048 px, una immagine ogni 5 s)."""
import json, os, shutil, subprocess, sys, time
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

EXT = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp')
MAX, PAD, SLOT, SEC = 12, 8, 8, 8
Image.MAX_IMAGE_PIXELS = 200_000_000
GRID = [(1, 1), (2, 1), (2, 2), (3, 2), (4, 3)]                     # colonne x righe della tavola
MONDI = {'hall': 'solo-vox-hall', 'oculandia': 'solo-vox-oculandia'}
TAVOLE = {'v_pc': (2048, 2048, 2 / 3), 'v_quest': (1536, 1536, 2 / 3), 'o': (2048, 1024, 2.0)}


def quando(p):
    """data dell'ultimo caricamento (le piu' nuove per prime)"""
    try: return int(subprocess.run(['git', 'log', '-1', '--format=%ct', '--', p], capture_output=True, text=True).stdout.strip())
    except ValueError: return int(os.path.getmtime(p))


def leggi(*cartelle):
    """[(data, nome, immagine verticale, immagine orizzontale)]"""
    g = {}
    for cartella in cartelle:
        for f in sorted(os.listdir(cartella)) if os.path.isdir(cartella) else []:
            p = os.path.join(cartella, f); nome, est = os.path.splitext(f)
            if est.lower() not in EXT:
                if f.upper() != 'LEGGIMI.TXT': print(f'::warning::{f}: formato non letto, usa JPG, PNG o WEBP')
                continue
            try:
                im = ImageOps.exif_transpose(Image.open(p)).convert('RGBA'); fondo = Image.new('RGBA', im.size, (8, 8, 14, 255)); im = Image.alpha_composite(fondo, im).convert('RGB')
            except Exception as e: print(f'::warning::{f}: immagine rovinata, saltata ({e})'); continue
            lato = nome[-1].lower() if nome[-2:].lower() in ('_v', '_o') else ''; x = g.setdefault((cartella, nome[:-2] if lato else f), {}); x[lato or 'v'] = im; x['t'] = max(x.get('t', 0), quando(p))
            if not lato: x['o'] = im
    out = sorted(((-x['t'], k[1], x.get('v', x.get('o')), x.get('o', x.get('v'))) for k, x in g.items()), key=lambda a: a[:2])
    if len(out) > MAX: print(f"::warning::{len(out)} pubblicita': si usano le {MAX} piu' nuove")
    return out[:MAX]


def adatta(im, w, h, ratio):
    """im in una casella w x h che nel mondo avra' proporzione ratio (la casella puo' essere schiacciata)"""
    W, H = (1024, round(1024 / ratio)) if ratio > 1 else (round(1024 * ratio), 1024)
    r = im.width / im.height; k = max(r / ratio, ratio / r)
    pieno = ImageOps.fit(im, (W, H), Image.LANCZOS)
    if k > 1.13:                                                       # formato diverso: intera, su se stessa sfocata
        pieno = ImageEnhance.Brightness(pieno.filter(ImageFilter.GaussianBlur(40))).enhance(0.45)
        dentro = ImageOps.contain(im, (W, H), Image.LANCZOS); pieno.paste(dentro, ((W - dentro.width) // 2, (H - dentro.height) // 2))
    iw, ih = w - 2 * PAD, h - 2 * PAD; q = pieno.resize((iw, ih), Image.LANCZOS); c = Image.new('RGB', (w, h))
    for dx, dy, box, sz in ((0, 0, (0, 0, 1, 1), (PAD, PAD)), (w - PAD, 0, (iw - 1, 0, iw, 1), (PAD, PAD)), (0, h - PAD, (0, ih - 1, 1, ih), (PAD, PAD)), (w - PAD, h - PAD, (iw - 1, ih - 1, iw, ih), (PAD, PAD)),
                            (PAD, 0, (0, 0, iw, 1), (iw, PAD)), (PAD, h - PAD, (0, ih - 1, iw, ih), (iw, PAD)), (0, PAD, (0, 0, 1, ih), (PAD, ih)), (w - PAD, PAD, (iw - 1, 0, iw, ih), (PAD, ih))):
        c.paste(q.crop(box).resize(sz), (dx, dy))                      # bordo ripetuto: da lontano le caselle non si sporcano a vicenda
    c.paste(q, (PAD, PAD)); return c


def tavola(ims, W, H, ratio, cols, rows):
    t = Image.new('RGB', (W, H)); cw, ch = W // cols, H // rows
    for i, im in enumerate(ims): t.paste(adatta(im, cw, ch, ratio), ((i % cols) * cw, (i // cols) * ch))   # casella 0 in alto a sinistra
    return t


def main(out, numero):
    shutil.rmtree(out, ignore_errors=True); ev = leggi('evento'); pagina = ''
    for mondo, sua in MONDI.items():
        d = f'{out}/{mondo}'; os.makedirs(d); lista = ev or leggi(sua, 'immagini'); n = len(lista); cols, rows = next(g for g in GRID if g[0] * g[1] >= max(n, 1))
        for nome, (W, H, ratio) in TAVOLE.items():
            if n == 0: break
            p = f'{d}/{nome}_0.jpg'; tavola([x[3 if nome == 'o' else 2] for x in lista], W, H, ratio, cols, rows).save(p, quality=88, optimize=True)
            for s in range(1, SLOT): shutil.copy(p, f'{d}/{nome}_{s}.jpg')   # stesso file con 8 nomi: il mondo ogni volta ne chiede uno diverso e non riceve la copia vecchia
        json.dump(dict(v=numero, slot=numero % SLOT, n=n, cols=cols, rows=rows, sec=SEC, evento=bool(ev), nomi=[x[1] for x in lista]), open(f'{d}/cartelloni.json', 'w', encoding='utf-8'))
        stato = "EVENTO: si vedono solo le immagini della cartella evento" if ev else f"{n} pubblicit&agrave; a rotazione" if n else "nessuna immagine: si vedono quelle di serie"
        pagina += f'<h2>VOX {mondo.upper()}</h2><p><b>{stato}</b></p>' + (f'<img src="{mondo}/v_pc_{numero % SLOT}.jpg?{numero}"><img src="{mondo}/o_{numero % SLOT}.jpg?{numero}">' if n else '')
        print(f'{mondo} n.{numero}: {n} pubblicita, tavola {cols}x{rows}, evento={bool(ev)}')
    open(f'{out}/index.html', 'w', encoding='utf-8').write(f'''<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Cartelloni VOX</title>
<style>body{{background:#0c0c14;color:#eee;font:16px system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}}img{{width:100%;border-radius:8px;margin:.4rem 0}}b{{color:#46e6ff}}</style>
<h1>Cartelloni VOX</h1><p>Aggiornamento n. {numero}, {time.strftime("%d/%m/%Y %H:%M", time.gmtime())} UTC. Chi entra adesso nel mondo vede queste; chi \u00e8 gi\u00e0 dentro entro circa 15 minuti.</p>{pagina}</html>''')


if __name__ == '__main__': main(sys.argv[1], int(sys.argv[2]))
