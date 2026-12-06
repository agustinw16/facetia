# Script de INGESTA WEB: descarga las paginas de la FACET y las guarda como texto.
r'''
QUE HACE:
1) Lee la lista de paginas (data/fuentes_web.txt) y separa las ACTIVAS (el bot las
   sigue) de las DESACTIVADAS (lineas con "# " adelante: ya las revisaste y no las queres).
2) Le pide a la FACET TODAS sus paginas, usando la API de WordPress: al sitio
   principal y a cada SUBSITIO de la lista SUBSITIOS (la FACET usa WordPress
   Multisite: cada carrera tiene su propio WordPress, invisible desde el sitio
   principal; ver el comentario de SUBSITIOS mas abajo). Son pocas consultas por
   sitio (2-3), no una por pagina.
3) Por cada pagina activa: convierte el HTML en texto limpio y lo guarda
   en data/raw/web/<nombre-de-la-pagina>.md
4) Borra los archivos de paginas que desactivaste o sacaste de la lista.
5) Si algun sitio tiene paginas NUEVAS (que no estan en la lista), las anota al final
   de fuentes_web.txt, DESACTIVADAS, para que las revises. Nunca entran solas al bot.

NO convierte nada en vectores: de eso se encarga cargar_documentos.py (en Render,
durante el build). Por eso este script NO necesita la clave de OpenAI.

CUANDO CORRE:
- Automaticamente cada viernes a las 21:00 (GitHub Actions, ver .github/workflows/).
- A mano, cuando quieras:
    cd chatbot-tesis-etapa3
    .\venv\Scripts\activate
    python -m scripts.actualizar_web

POR QUE EL ARCHIVO GENERADO NO TIENE "fecha de descarga":
Si una pagina no cambio, el archivo tiene que quedar EXACTAMENTE igual al de la semana
anterior. Asi Git no ve cambios, no se hace commit y Render no vuelve a publicar el bot.
Si guardaramos la fecha de descarga, el archivo cambiaria todas las semanas.
'''


# Importacion de modulos
'''
hashlib: para acortar nombres de archivo demasiado largos (ver nombre_de_archivo).
re: expresiones regulares, para limpiar espacios repetidos.
time: para esperar entre un intento y otro cuando el sitio no responde.
html.unescape: traduce codigos HTML como "&#8211;" a su caracter (para los titulos).
pathlib.Path: para leer y escribir archivos de forma comoda.
urllib.parse.urlparse: separa un link en partes (dominio, ruta...). Lo usamos para
  armar el nombre del archivo a partir de la direccion de la pagina.
requests: para pedirle las paginas a la API de WordPress (ya estaba instalada).
bs4.BeautifulSoup: convierte el HTML de la pagina en texto (libreria NUEVA).
'''
import hashlib
import re
import time
from html import unescape
from pathlib import Path
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup


# Archivo con la lista de paginas a seguir (un link por linea).
ARCHIVO_FUENTES = Path("data/fuentes_web.txt")

# Carpeta donde se guardan las paginas convertidas a texto.
CARPETA_SALIDA = Path("data/raw/web")

# Direccion base del sitio principal de la FACET.
SITIO_PRINCIPAL = "https://www.facet.unt.edu.ar"

# SUBSITIOS: la FACET usa WordPress Multisite. Cada carrera (y algunas areas) tiene
# su PROPIO WordPress independiente, en una sub-direccion del mismo dominio
# (ej: facet.unt.edu.ar/ingelectrica/), con su propia API, invisible desde el sitio
# principal. El sitemap y la API del sitio principal NO los mencionan: por eso hay
# que listarlos a mano aca. Si la FACET crea una carrera nueva con su propio
# subsitio, hay que agregar su direccion a esta lista (no se descubren solos).
SUBSITIOS = [
    "ingelectrica", "cic", "ingelectronica", "ingindustrial", "ingmecanica",
    "ingenieriaquimica", "ingbiomedica", "ingcomputacion", "ingenieria-azucarera",
    "agrimensura", "geodesia-geofisica", "licinformatica", "licfisica",
    "tecfisica", "tecfisicaambiental", "programadoruniversitario",
    "disenoiluminacion", "ingenieriainformatica", "tecnicatura-azucarera",
    "licenciaturamatematica",
    "celefe", "cyt", "posgrado", "revistacet", "tiitucuman", "ingreso",
]

# Todos los sitios a consultar: el principal + cada subsitio.
SITIOS = [SITIO_PRINCIPAL] + [f"{SITIO_PRINCIPAL}/{slug}" for slug in SUBSITIOS]

# Nos identificamos ante el sitio con un nombre generico (buena practica).
CABECERAS = {"User-Agent": "ChatbotTesisFACET/1.0 (actualizacion semanal)"}

# Si el sitio no responde: cuantas veces lo intentamos en total y cuanto esperamos
# entre un intento y otro. Un minuto le da tiempo a la web de recuperarse.
INTENTOS = 3
ESPERA_ENTRE_INTENTOS = 60   # segundos

# Paginas con menos palabras que esto se saltean (suelen ser solo links o imagenes).
MINIMO_PALABRAS = 20

# Etiquetas HTML que son "bloques": despues de cada una va un salto de linea.
BLOQUES = ["p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article"]

# Titulo de la seccion de fuentes_web.txt donde el script anota las paginas nuevas.
TITULO_NUEVAS = "# ===== PAGINAS NUEVAS DETECTADAS (revisar) ====="

# En fuentes_web.txt los datos de referencia ("# Titulo | act. ...") arrancan en la
# columna 105. Rellenamos con espacios hasta ahi para que las lineas nuevas queden alineadas.
ANCHO_LINK = 104


def normalizar(link):
    '''
    Unifica el formato de un link para poder compararlos: sin espacios y con "/" al final.
    Ej: "https://www.facet.unt.edu.ar/autoridades" -> "https://www.facet.unt.edu.ar/autoridades/"
    '''
    link = link.strip()
    return link if link.endswith("/") else link + "/"


def leer_fuentes():
    '''
    Lee data/fuentes_web.txt y separa los links en dos listas:
    - activos:      lineas que EMPIEZAN con el link -> el bot sigue esa pagina.
    - desactivados: lineas que empiezan con "# " y despues el link -> ya la revisaste y
      no la queres. El bot no la sigue, pero el script sabe que ya la conoces y no la
      anota como nueva.
    Las demas lineas (vacias o comentarios comunes) se ignoran.
    Lo que esta despues del link (a partir del siguiente "#") son datos de referencia.

    Devuelve:
        (activos, desactivados): dos listas de links.
    '''
    activos = []
    desactivados = []
    for linea in ARCHIVO_FUENTES.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        desactivada = linea.startswith("#")      # True si la linea empieza con "#"
        resto = linea.lstrip("#").strip()          # la linea sin los "#" del principio
        if not resto.startswith("http"):
            continue                               # linea vacia o comentario comun
        link = normalizar(resto.split("#")[0])    # el link es lo que esta antes del siguiente "#"
        if desactivada:
            desactivados.append(link)
        else:
            activos.append(link)
    return activos, desactivados


def pedir_tanda(sitio, tanda):
    '''
    Pide UNA tanda de hasta 100 paginas a la API de WordPress de UN sitio, con
    reintentos.

    Si el sitio no responde (se cayo, tarda mas de 60 segundos o devuelve un error),
    espera ESPERA_ENTRE_INTENTOS segundos y vuelve a probar, hasta INTENTOS veces.
    Si falla todas las veces, deja pasar el error: quien llama decide si eso corta
    TODO el script (sitio principal) o si solo se saltea ESE sitio (subsitios).

    Parametros:
        sitio: direccion base del sitio (ej: "https://www.facet.unt.edu.ar" o
               "https://www.facet.unt.edu.ar/ingelectrica").
        tanda: numero de pagina de resultados (1, 2, 3...).

    Devuelve:
        la respuesta de la API (las paginas y el encabezado X-WP-TotalPages).
    '''
    for intento in range(1, INTENTOS + 1):
        try:
            respuesta = requests.get(
                f"{sitio}/wp-json/wp/v2/pages",
                params={"per_page": 100, "page": tanda, "_fields": "link,title,modified,content"},
                headers=CABECERAS,
                timeout=60,
            )
            # raise_for_status() convierte una respuesta de error del sitio (ej: 500)
            # en una excepcion, para tratarla igual que una caida.
            respuesta.raise_for_status()
            return respuesta
        # RequestException agrupa todos los errores de requests: sin conexion,
        # demora (timeout) y respuestas de error.
        except requests.RequestException as error:
            if intento == INTENTOS:
                raise   # era el ultimo intento: "raise" solo relanza el mismo error
            print(f"  [REINTENTO] {sitio} no respondio (intento {intento} de {INTENTOS}): {error}")
            print(f"  [REINTENTO] Esperando {ESPERA_ENTRE_INTENTOS} segundos para volver a probar...")
            time.sleep(ESPERA_ENTRE_INTENTOS)


def descargar_paginas_de_sitio(sitio):
    '''
    Pide TODAS las paginas publicadas de UN sitio (el principal o un subsitio).

    La API devuelve como maximo 100 paginas por consulta, asi que pedimos de a
    "tandas" (page=1, page=2...). El encabezado X-WP-TotalPages de la respuesta
    dice cuantas tandas hay en total.

    Devuelve:
        diccionario {link: pagina}, donde pagina es un dict con title, modified y content.
    '''
    paginas = {}
    tanda = 1
    while True:
        respuesta = pedir_tanda(sitio, tanda)

        for pagina in respuesta.json():
            paginas[normalizar(pagina["link"])] = pagina

        total_tandas = int(respuesta.headers.get("X-WP-TotalPages", 1))
        if tanda >= total_tandas:
            break
        tanda += 1
    return paginas


def descargar_todas_las_paginas():
    '''
    Pide TODAS las paginas publicadas de TODOS los sitios (el principal + cada
    subsitio de SUBSITIOS) y las junta en un solo diccionario.

    Si el SITIO PRINCIPAL no responde (agoto los reintentos), se corta todo el
    script sin tocar ningun archivo: ahi vive la mayoria del contenido, una falla
    ahi es grave. Si un SUBSITIO no responde, en cambio, se lo saltea con un
    aviso y se sigue con el resto: son 26 sitios independientes, no tiene sentido
    perder la actualizacion de todos por uno solo que este caido. Sus paginas
    simplemente no apareceran en el resultado de esta corrida, y main() las deja
    como estaban (no las borra: ver el manejo de "pagina is None" mas abajo).

    Devuelve:
        diccionario {link: pagina}, con las paginas de todos los sitios que
        respondieron.
    '''
    paginas = descargar_paginas_de_sitio(SITIO_PRINCIPAL)

    for sitio in SITIOS[1:]:
        try:
            paginas.update(descargar_paginas_de_sitio(sitio))
        except requests.RequestException as error:
            print(f"  [AVISO] Subsitio no disponible, se saltea esta corrida: {sitio} ({error})")

    return paginas


def html_a_texto(html):
    '''
    Convierte el HTML de una pagina en texto limpio y legible.

    - Saca lo que no es contenido (scripts, estilos, imagenes).
    - Convierte cada tabla en filas del tipo "- celda | celda | celda", para que el
      bot entienda que importe corresponde a que tramite, que fecha a que evento, etc.
    - Respeta los saltos de linea entre parrafos, titulos y elementos de listas.
    '''
    sopa = BeautifulSoup(html, "html.parser")

    # 1) Sacamos lo que no es texto.
    for etiqueta in sopa(["script", "style", "img", "iframe", "noscript"]):
        etiqueta.decompose()

    # 2) Tablas -> una linea por fila.
    for tabla in sopa.find_all("table"):
        filas = []
        for fila in tabla.find_all("tr"):
            celdas = [celda.get_text(" ", strip=True) for celda in fila.find_all(["th", "td"])]
            celdas = [celda for celda in celdas if celda]   # descartamos celdas vacias
            if celdas:
                filas.append("- " + " | ".join(celdas))
        tabla.replace_with("\n" + "\n".join(filas) + "\n")

    # 3) Saltos de linea: <br> y el final de cada bloque.
    for salto in sopa.find_all("br"):
        salto.replace_with("\n")
    for bloque in sopa.find_all(BLOQUES):
        bloque.insert_after("\n")

    # 4) Extraemos el texto y limpiamos espacios repetidos linea por linea.
    lineas = [re.sub(r"\s+", " ", linea).strip() for linea in sopa.get_text(" ").splitlines()]

    # 5) Dejamos como maximo UNA linea vacia seguida.
    resultado = []
    for linea in lineas:
        if linea or (resultado and resultado[-1]):
            resultado.append(linea)
    return "\n".join(resultado).strip()


def titulo_de(pagina):
    '''
    Devuelve el titulo de una pagina como texto comun.
    Puede venir con codigos HTML (ej: "&#8211;" en vez de un guion): unescape() los traduce.
    (No usamos BeautifulSoup aca: con titulos como "Mesa Especial y/o Libre" cree que
    es la ruta de un archivo y muestra una advertencia que ensucia la salida.)
    '''
    return unescape(pagina["title"]["rendered"]).strip()


# Windows no deja rutas de mas de 260 caracteres (salvo que se habilite una opcion
# especial). Algunas paginas viejas de WordPress tienen un "slug" gigante (el titulo
# completo convertido en URL): sin este limite, el nombre de archivo solo ya se come
# los 260 caracteres y el script se cae con un FileNotFoundError al guardarlo.
MAX_LARGO_NOMBRE = 100


def nombre_de_archivo(link):
    '''
    Arma el nombre del archivo a partir de la direccion de la pagina.
    Ej: ".../pago-de-tramites/"              -> "pago-de-tramites.md"
        ".../departamentos/fisica/"          -> "departamentos_fisica.md"
        "https://www.facet.unt.edu.ar/" (inicio) -> "inicio.md"

    Si el nombre resultante supera MAX_LARGO_NOMBRE caracteres, lo recorta y le
    agrega un hash corto del nombre completo. El hash evita que dos paginas
    distintas que recorten igual (mismo principio, title gigante parecido)
    terminen pisandose en el mismo archivo.
    '''
    ruta = urlparse(link).path.strip("/")
    nombre = ruta.replace("/", "_") or "inicio"

    if len(nombre) > MAX_LARGO_NOMBRE:
        hash_corto = hashlib.md5(nombre.encode("utf-8")).hexdigest()[:8]
        nombre = f"{nombre[:MAX_LARGO_NOMBRE]}_{hash_corto}"

    return nombre + ".md"


def anotar_paginas_nuevas(paginas, conocidas):
    '''
    Busca paginas del sitio que NO estan en fuentes_web.txt (ni activas ni desactivadas)
    y las agrega al final del archivo, DESACTIVADAS, para que las revises.

    - Nunca entran solas al bot: la activas vos, borrando el "# " del principio.
    - Como quedan anotadas, la semana siguiente ya son "conocidas" y no se repiten.
    - Las paginas nuevas casi sin texto NO se anotan todavia: si mas adelante les
      cargan contenido, se anotan en ese momento (asi no se pierde ninguna).

    Parametros:
        paginas: el diccionario {link: pagina} de descargar_todas_las_paginas().
        conocidas: conjunto con TODOS los links de la lista (activos + desactivados).

    Devuelve:
        cuantas paginas nuevas se anotaron.
    '''
    lineas_nuevas = []
    for link, pagina in paginas.items():
        if link in conocidas:
            continue
        palabras = len(html_a_texto(pagina["content"]["rendered"]).split())
        if palabras < MINIMO_PALABRAS:
            continue
        # Mismo formato que el resto del archivo, pero con "# " adelante (= desactivada).
        # ljust() rellena con espacios a la derecha, para alinear los datos de referencia.
        datos = f"{titulo_de(pagina)} | act. {pagina['modified'][:10]} | {palabras} palabras"
        lineas_nuevas.append(f"# {link.ljust(ANCHO_LINK - 3)} # {datos}")
        print(f"  [NUEVA] {link} -> anotada al final de {ARCHIVO_FUENTES.name}, desactivada")

    if not lineas_nuevas:
        return 0

    texto_actual = ARCHIVO_FUENTES.read_text(encoding="utf-8")

    # Si la ultima linea del archivo no termina en Enter, lo agregamos primero
    # (si no, la primera linea nueva quedaria pegada a la ultima que ya habia).
    agregado = "" if texto_actual.endswith("\n") else "\n"

    # El titulo de la seccion se escribe UNA sola vez: la primera vez que hay nuevas.
    if TITULO_NUEVAS not in texto_actual:
        agregado += (
            f"\n\n{TITULO_NUEVAS}\n"
            f"# Para que el bot siga una de estas paginas, borra el \"# \" del principio de su linea.\n"
        )
    agregado += "\n".join(lineas_nuevas) + "\n"

    # "a" (append) agrega al final sin tocar el resto del archivo.
    with open(ARCHIVO_FUENTES, "a", encoding="utf-8", newline="\n") as archivo:
        archivo.write(agregado)
    return len(lineas_nuevas)


def main():
    '''
    Flujo completo: leer la lista -> descargar -> convertir -> guardar -> limpiar
    -> anotar paginas nuevas.
    '''
    activos, desactivados = leer_fuentes()
    print(f"[WEB] Lista de fuentes: {len(activos)} paginas activas y {len(desactivados)} desactivadas.")

    paginas = descargar_todas_las_paginas()
    print(f"[WEB] El sitio tiene {len(paginas)} paginas publicadas.")

    CARPETA_SALIDA.mkdir(parents=True, exist_ok=True)

    # Nombres de los archivos que tienen que quedar en la carpeta al terminar.
    a_conservar = set()

    for link in activos:
        nombre = nombre_de_archivo(link)
        pagina = paginas.get(link)

        # La pagina ya no existe en el sitio (la borraron o le cambiaron la direccion).
        # Conservamos el archivo de la semana anterior, si habia, y avisamos.
        # Si le cambiaron la direccion, la nueva aparece al final de fuentes_web.txt.
        if pagina is None:
            print(f"  [AVISO] No se encontro en el sitio (¿la borraron o cambio de direccion?): {link}")
            if (CARPETA_SALIDA / nombre).exists():
                a_conservar.add(nombre)
            continue

        texto = html_a_texto(pagina["content"]["rendered"])
        if len(texto.split()) < MINIMO_PALABRAS:
            print(f"  [SKIP] Casi sin texto: {link}")
            continue

        # "2026-10-09T10:20:00" -> "09/10/2026"
        anio, mes, dia = pagina["modified"][:10].split("-")

        contenido = (
            f"# {titulo_de(pagina)}\n"
            f"Fuente: {link}\n"
            f"Ultima modificacion en la web: {dia}/{mes}/{anio}\n"
            f"\n"
            f"{texto}\n"
        )

        # newline="\n": mismo formato de fin de linea en Windows y en GitHub (Linux),
        # asi el archivo generado es identico en los dos lados.
        (CARPETA_SALIDA / nombre).write_text(contenido, encoding="utf-8", newline="\n")
        a_conservar.add(nombre)
        print(f"  [OK] {nombre} ({len(texto.split())} palabras)")

    # Borramos los archivos de paginas que ya no estan activas en la lista de fuentes.
    for archivo in CARPETA_SALIDA.glob("*.md"):
        if archivo.name not in a_conservar:
            archivo.unlink()
            print(f"  [BORRADO] {archivo.name} (ya no esta activa en la lista de fuentes)")

    # Paginas del sitio que no estan en la lista: se anotan desactivadas, para revisar.
    # El "|" une los dos conjuntos: todos los links que ya conoces.
    nuevas = anotar_paginas_nuevas(paginas, set(activos) | set(desactivados))

    print(f"[WEB] Listo: {len(a_conservar)} archivos en {CARPETA_SALIDA}/")
    if nuevas:
        print(f"[WEB] Paginas nuevas para revisar (al final de {ARCHIVO_FUENTES}): {nuevas}")


if __name__ == "__main__":
    main()
