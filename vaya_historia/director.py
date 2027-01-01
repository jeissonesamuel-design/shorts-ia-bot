"""Director: la IA elige piezas del catalogo (y puede armar objetos simples). No escribe codigo."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

CAT = json.loads((Path(__file__).parent / "catalogo.json").read_text(encoding="utf-8"))
_lista = "\n".join(f"- {k}: {', '.join(v)}" for k, v in CAT.items())

DIRECTOR_SYSTEM = f"""Eres director de un video vertical de TikTok estilo «En este pueblo…». Recibes la narracion.
Devuelve SOLO JSON: {{"escenas": [ {{...}} ]}} con 35 a 45 escenas en orden, una cada 2 o 3 segundos,
repartidas por TODA la narracion hasta la ultima frase.
Cada escena: "palabra" (palabra EXACTA de la narracion donde empieza), "lugar", "hora", "toma", "accion",
"expresion", "personajes" (lista de 1 a 3; el primero es el que se ve de cerca),
y opcionales "accesorio", "grande", "efecto", "texto" (maximo 5 palabras, para pizarra, cartel o pantalla),
"objeto" (solo si la historia pide algo que NO esta en accesorio: lista de 1 a 10 formas
{{"forma": "caja|cilindro|esfera|cono", "tam": [x,y,z], "pos": [x,y,z], "color": "#rrggbb", "brilla": false}},
medidas entre 0.03 y 0.6, pos relativa a la mano).
Valores permitidos:
{_lista}
Reglas: cada escena muestra lo que se dice en ese momento. No repitas la misma toma dos veces seguidas.
Alterna planos cercanos y generales. Usa al menos 5 lugares y 4 personajes distintos en el video. Usa toma "pantalla" con "texto"
para alertas o mensajes. Usa "sombra" o "misterioso" SOLO si la narracion los menciona.
Usa accesorios y efectos, pero no en todas las escenas.
Cuando algo sea enorme usa "grande". Cuando pase algo sorprendente usa expresion "shock" (todos reaccionan)
cuando ganen algo usa accion "celebrar" y cuando alguien falle, pierda o se equivoque usa accion "caer". En la primera escena pon algo impactante en "grande"."""


def normal(w: str) -> str:
    n = unicodedata.normalize("NFKD", str(w).lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in n if not unicodedata.combining(c)))


def _objeto(partes) -> list:
    limpio = []
    for p in (partes if isinstance(partes, list) else [])[:10]:
        try:
            if p["forma"] not in ("caja", "cilindro", "esfera", "cono") or not re.fullmatch(r"#[0-9a-fA-F]{6}", p["color"]):
                continue
            tam = [min(0.6, max(0.03, float(v))) for v in p["tam"]]
            pos = [min(0.8, max(-0.8, float(v))) for v in p["pos"]]
            if len(tam) == 3 and len(pos) == 3:
                limpio.append({"forma": p["forma"], "tam": tam, "pos": pos, "color": p["color"], "brilla": p.get("brilla") is True})
        except (KeyError, TypeError, ValueError):
            continue
    return limpio


def _escena(e: dict) -> dict:
    s = {"palabra": normal(e.get("palabra", ""))}
    for campo, defecto in [("lugar", "calle"), ("hora", "dia"), ("toma", "medio"), ("accion", "quieto"), ("expresion", "neutral")]:
        s[campo] = e.get(campo) if e.get(campo) in CAT[campo] else defecto
    for campo in ("accesorio", "grande", "efecto"):
        if e.get(campo) in CAT[campo]:
            s[campo] = e[campo]
    gente = e.get("personajes") if isinstance(e.get("personajes"), list) else []
    s["personajes"] = [p for p in gente if p in CAT["personajes"]][:3] or ["protagonista"]
    if isinstance(e.get("texto"), str):
        s["texto"] = e["texto"][:40]
    if e.get("objeto"):
        s["objeto"] = _objeto(e["objeto"])
    return s


def limpiar_plan(respuesta: dict) -> list[dict]:
    plan = [_escena(e) for e in (respuesta.get("escenas") or [])[:60] if isinstance(e, dict)]
    if len(plan) < 20:
        raise ValueError(f"La IA devolvio solo {len(plan)} escenas validas")
    return variar(plan)


# Lugares cercanos a cada uno, para no quedarse todo el video en el mismo cuarto
VECINOS = {"hospital": ["pasillo", "calle", "sala"], "cuarto": ["sala", "cocina", "calle"], "sala": ["cocina", "calle", "cuarto"],
           "cocina": ["sala", "parque", "calle"], "aula": ["pasillo", "cancha", "biblioteca"], "pasillo": ["aula", "calle", "biblioteca"],
           "calle": ["plaza", "parque"], "plaza": ["calle", "parque"], "parque": ["plaza", "bosque", "calle"],
           "bosque": ["cueva", "parque", "cementerio"], "tienda": ["calle", "plaza", "sala"], "policia": ["calle", "pasillo", "plaza"]}
PLANOS = ["general", "medio", "cara", "lado", "bajo", "medio", "arriba", "general", "ojos", "lado", "espalda", "seguir"]
REPARTO = ["amiga", "mama", "abuelo", "maestra", "amigo", "doctor", "hermana", "policia", "abuela", "hermano"]


def variar(plan: list[dict]) -> list[dict]:
    anterior, racha, salidas, turno = None, 0, 0, 0
    for i, e in enumerate(plan):
        # 1) nunca mas de 3 escenas seguidas en el mismo sitio
        base = e["lugar"]
        racha = racha + 1 if base == anterior else 1
        anterior = base
        if racha > 3 and (racha - 4) % 5 < 2 and not e.get("grande"):
            otros = VECINOS.get(base, ["calle", "plaza", "parque"])
            e["lugar"] = otros[salidas % len(otros)]
            salidas += (racha - 4) % 5 == 1
        # 2) planos siempre distintos (la pantalla se respeta, pero no dos seguidas)
        if e["toma"] != "pantalla" or (i and plan[i - 1]["toma"] == "pantalla"):
            e["toma"] = PLANOS[i % len(PLANOS)]
        # 3) cada pocas escenas, plano de reaccion de otra persona
        if i % 4 == 2 and e["toma"] != "pantalla":
            principal = e["personajes"][0]
            otro = next((p for p in e["personajes"][1:] if p != "todos"), None)
            if not otro:
                otro = REPARTO[turno % len(REPARTO)]
                turno += 1
            if otro != principal:
                e["personajes"] = [otro, principal]
                e.pop("accesorio", None)
                e.pop("objeto", None)
        # 4) acompanante para conversar en vez de un solo muneco parado
        elif len(e["personajes"]) == 1 and i % 2 and e["toma"] in ("medio", "lado", "general"):
            e["personajes"].append(REPARTO[(i // 6) % len(REPARTO)])
    return plan


# Respaldo sin IA: elige piezas por las palabras de la historia
LUGARES = {"aula": "escuela clase maestra colegio", "cuarto": "cuarto cama dormir desperte habitacion", "sala": "casa sala televisor",
           "cocina": "cocina comida cena", "hospital": "hospital doctor enfermo", "bosque": "bosque arboles", "cementerio": "cementerio tumba muerto",
           "playa": "playa mar", "parque": "parque", "plaza": "plaza fuente", "tienda": "tienda compre", "biblioteca": "biblioteca libros",
           "cancha": "cancha partido pelota", "refugio": "refugio bunker", "cueva": "cueva", "policia": "policia carcel", "faro": "faro", "pasillo": "pasillo"}
COSAS = {"celular": "celular telefono", "llave": "llave", "linterna": "linterna", "espada": "espada", "libro": "libro", "carta": "carta",
         "regalo": "regalo", "cofre": "cofre tesoro", "vela": "vela", "corona": "corona rey reina", "mascara": "mascara", "pulsera": "pulsera",
         "mochila": "mochila", "globo": "globo", "paraguas": "paraguas", "mapa": "mapa", "dinero": "dinero billetes", "reloj": "reloj",
         "osito": "peluche osito", "pocion": "pocion", "camara": "camara foto", "flor": "flor"}


def _buscar(tabla: dict, trozo: set):
    return next((k for k, v in tabla.items() if set(v.split()) & trozo), None)


def plan_automatico(narracion: str) -> list[dict]:
    palabras = narracion.split()
    tomas = ["general", "cara", "medio", "bajo", "lado", "arriba", "ojos"]
    plan, lugar, hora = [], "calle", "dia"
    for i in range(0, len(palabras), 6):
        trozo = {normal(p) for p in palabras[i:i + 6]}
        n = len(plan)
        lugar = _buscar(LUGARES, trozo) or ("calle" if n % 5 == 0 else lugar)
        if trozo & {"noche", "medianoche", "oscuro", "oscuridad"}:
            hora = "noche"
        e = {"palabra": palabras[i], "lugar": lugar, "hora": hora, "toma": tomas[n % len(tomas)],
             "expresion": "shock" if n % 3 == 1 else "worried",
             "accion": "correr" if trozo & {"corri", "corren", "correr", "huir", "corrimos"} else "quieto",
             "accesorio": _buscar(COSAS, trozo),
             "personajes": ["protagonista", "todos"] if trozo & {"todos", "nadie", "pueblo"} else ["protagonista"]}
        plan.append(_escena(e))
    return variar(plan)


def construir_story_js(plan: list[dict]) -> str:
    return "// Generado por director.py\nexport const PLAN = " + json.dumps(plan) + ";\n"
