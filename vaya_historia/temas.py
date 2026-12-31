"""Variedad de historias: cada video sale con una combinacion distinta de genero, lugar, protagonista y premisa."""
import random

GENEROS = ["comedia absurda", "romance escolar", "misterio", "terror suave", "superpoderes", "fantasia magica",
           "ciencia ficcion", "drama familiar con final emotivo", "venganza justa contra un abusivo", "aventura de tesoro",
           "competencia entre vecinos", "viaje en el tiempo"]
LUGARES = ["la escuela", "el hospital", "la tienda", "la playa", "la cancha", "la biblioteca", "la cocina de la casa",
           "la plaza", "la estacion de policia", "el faro", "una cueva", "el bosque", "un refugio bajo tierra", "el parque"]
PROTAGONISTAS = ["un niño nuevo en el pueblo", "dos hermanos", "la maestra", "el doctor", "la abuela", "una pareja de amigos",
                 "el policia novato", "el alcalde", "una mama", "el unico que no cumple la regla"]
REGLAS = [
    "todos ven un numero sobre la cabeza que dice cuanto dinero valen sus secretos",
    "cada persona recibe un superpoder al cumplir diez años y al protagonista le toca uno ridiculo",
    "esta prohibido decir mentiras porque la nariz empieza a brillar",
    "cada quien tiene una pulsera que cambia de color con quien lo quiere de verdad",
    "los regalos que se abren se vuelven tan grandes como el cariño de quien los dio",
    "el dinero solo sirve si ayudaste a alguien ese dia",
    "cuando alguien rie muy fuerte empieza a flotar",
    "cada lunes todos intercambian de edad",
    "las mascotas hablan durante una sola hora",
    "quien llega tarde tiene que usar una corona y mandar todo el dia",
    "los deseos escritos en un globo se cumplen al reves",
    "una puerta aparece solo para quien pidio perdon",
    "la comida que cocinas muestra lo que sientes",
    "una maquina reparte el trabajo de cada quien por sorteo",
    "las notas del examen aparecen en el cielo",
    "nadie puede salir de casa sin decir su miedo en voz alta",
    "un autobus recoge a quien cumplio su sueño",
    "el reloj de la plaza regala un dia repetido a una sola persona",
    "cada libro que abres te mete dentro de su historia",
    "al cumplir dieciocho te dan un cofre con la herencia de tu vida pasada",
]


def idea_al_azar() -> str:
    r = random.SystemRandom()
    return (f"Inventa una historia original «En este pueblo…». Genero: {r.choice(GENEROS)}. Empieza en {r.choice(LUGARES)}. "
            f"Protagonista: {r.choice(PROTAGONISTAS)}. Regla del pueblo (puedes mejorarla): {r.choice(REGLAS)}. "
            "No uses sombras, ojos rojos, dobles ni llamadas de medianoche.")
