"""Genera las 3 caras (30x30 cm, 300 DPI) del cubo-laberinto para esquina
y una vista previa de cómo se ve montado.

Uso: python3 generar.py
"""
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CM = 30.0                 # lado de cada cara en cm
DPI = 300
PX = round(CM / 2.54 * DPI)   # 3543 px
SS = 2                    # supersampling para bordes suaves
N = 6                     # celdas del laberinto por lado -> rejilla de 13x13 bloques
G = 2 * N + 1
DEPTH = 0.42              # altura de muros (en unidades de bloque)


def make_maze(seed):
    rnd = random.Random(seed)
    g = np.ones((G, G), dtype=bool)  # True = muro
    stack = [(0, 0)]
    seen = {(0, 0)}
    g[1, 1] = False
    while stack:
        r, c = stack[-1]
        nb = [(r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
              if 0 <= r + dr < N and 0 <= c + dc < N and (r + dr, c + dc) not in seen]
        if not nb:
            stack.pop()
            continue
        nr, nc = rnd.choice(nb)
        g[2 * nr + 1, 2 * nc + 1] = False
        g[r + nr + 1, c + nc + 1] = False
        seen.add((nr, nc))
        stack.append((nr, nc))
    # abrir algunos muros extra para que se vea más "arquitectónico"
    for _ in range(4):
        r, c = rnd.randrange(1, G - 1), rnd.randrange(1, G - 1)
        if (r + c) % 2 == 1 and r % 2 != c % 2:
            g[r, c] = False
    return g


def render_face(grid, tone, path):
    W = PX * SS
    u = W / G
    d = DEPTH * u
    shade = lambda v: tuple(int(min(255, v * tone)) for _ in range(3))

    # suelo con oclusión ambiental cerca de los muros
    wall = np.kron(grid.astype(np.float32), np.ones((1, 1)))
    wall_img = Image.fromarray((wall * 255).astype(np.uint8)).resize((W, W), Image.NEAREST)
    # sombra proyectada hacia la esquina (abajo-derecha)
    sh = Image.new("L", (W, W), 0)
    sh.paste(wall_img, (int(u * 0.18), int(u * 0.18)))
    sh = sh.filter(ImageFilter.GaussianBlur(u * 0.22))
    ao = wall_img.filter(ImageFilter.GaussianBlur(u * 0.35))
    sh = np.asarray(sh, np.float32) / 255
    ao = np.asarray(ao, np.float32) / 255
    floor = 214 - 70 * sh - 25 * ao
    # leve degradado general
    yy, xx = np.mgrid[0:W, 0:W] / W
    floor = floor * (0.94 + 0.06 * (1 - (xx + yy) / 2))
    floor = np.clip(floor * tone, 0, 255).astype(np.uint8)
    img = Image.fromarray(floor).convert("RGB")
    dr = ImageDraw.Draw(img)

    cells = [(r, c) for r in range(G) for c in range(G) if grid[r, c]]
    cells.sort(key=lambda rc: rc[0] + rc[1])  # de lejos a cerca de la esquina
    for r, c in cells:
        x0, y0, x1, y1 = c * u, r * u, (c + 1) * u, (r + 1) * u
        # lado derecho y lado inferior (los que miran hacia el vértice)
        dr.polygon([(x1 - d, y0 - d), (x1, y0), (x1, y1), (x1 - d, y1 - d)], fill=shade(178))
        dr.polygon([(x0 - d, y1 - d), (x1 - d, y1 - d), (x1, y1), (x0, y1)], fill=shade(150))
    for r, c in cells:
        x0, y0, x1, y1 = c * u, r * u, (c + 1) * u, (r + 1) * u
        dr.rectangle([x0 - d, y0 - d, x1 - d, y1 - d], fill=shade(246))
    # aristas sutiles en tops
    for r, c in cells:
        x0, y0, x1, y1 = c * u, r * u, (c + 1) * u, (r + 1) * u
        for dc, dr_, edge in ((1, 0, "r"), (0, 1, "b")):
            rr, cc = r + dr_, c + dc
            if rr >= G or cc >= G or not grid[rr, cc]:
                if edge == "r":
                    dr.line([(x1 - d, y0 - d), (x1 - d, y1 - d)], fill=shade(225), width=SS * 2)
                else:
                    dr.line([(x0 - d, y1 - d), (x1 - d, y1 - d)], fill=shade(225), width=SS * 2)

    img = img.resize((PX, PX), Image.LANCZOS)
    img.save(path, dpi=(DPI, DPI))
    return img


def with_guides(img, path, label):
    """Versión con marca de la esquina que va al vértice (sólo referencia)."""
    g = img.copy()
    dr = ImageDraw.Draw(g)
    s = PX
    dr.polygon([(s, s), (s - 260, s), (s, s - 260)], fill=(230, 40, 40))
    dr.text((40, 40), label, fill=(230, 40, 40))
    g.thumbnail((900, 900))
    g.save(path)


def mockup(faces, path):
    """Vista isométrica: las 3 caras se unen en el vértice central."""
    S = 1400
    out = Image.new("RGB", (S, S), (255, 255, 255))
    C = np.array([S / 2, S / 2 - 60])
    a = 520  # lado proyectado
    c30, s30 = np.cos(np.pi / 6) * a, np.sin(np.pi / 6) * a
    up, lft, rgt = np.array([0, -a]), np.array([-c30, s30]), np.array([c30, s30])
    # Para cada cara: la esquina (PX,PX) de la imagen = vértice C.
    # vectores destino para los ejes -x (hacia izquierda de la imagen) y -y (hacia arriba)
    specs = [
        (faces[0], np.array([-c30, -s30]), np.array([c30, -s30])),  # techo
        (faces[1], np.array([-c30, -s30]), np.array([0, a])),                                        # pared izq.
        (faces[2], np.array([0, a]), np.array([c30, -s30])),                                        # pared der.
    ]
    for img, ex, ey in specs:
        # punto imagen p=(x,y): dest = C + (PX-x)/PX*ex + (PX-y)/PX*ey
        M = np.array([[-ex[0], -ey[0]], [-ex[1], -ey[1]]]) / PX
        t = C + ex + ey
        Mi = np.linalg.inv(M)
        bi = -Mi @ t
        mask = Image.new("L", (PX, PX), 255)
        warped = img.transform((S, S), Image.AFFINE,
                               (Mi[0, 0], Mi[0, 1], bi[0], Mi[1, 0], Mi[1, 1], bi[1]),
                               resample=Image.BICUBIC)
        m = mask.transform((S, S), Image.AFFINE,
                           (Mi[0, 0], Mi[0, 1], bi[0], Mi[1, 0], Mi[1, 1], bi[1]),
                           resample=Image.BILINEAR)
        out.paste(warped, (0, 0), m)
    out.save(path)


if __name__ == "__main__":
    names = [("cara_1_techo_30x30cm.png", 1.00, 11),
             ("cara_2_pared_izquierda_30x30cm.png", 0.90, 22),
             ("cara_3_pared_derecha_30x30cm.png", 0.80, 33)]
    faces = []
    for fn, tone, seed in names:
        faces.append(render_face(make_maze(seed), tone, fn))
        with_guides(faces[-1], "guia_" + fn, "Esquina roja = vertice")
    mockup(faces, "vista_previa_montado.png")
    print(PX, "px por lado")
