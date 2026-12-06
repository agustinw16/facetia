# Importacion de modulos
'''
os: libreria estandar de Python para acceder a variables de entorno.
dotenv: libreria externa que lee el archivo .env y carga sus valores en os.environ.
       Sin esto, las variables del .env solo existirian "en el archivo" pero no
       estarian accesibles desde el codigo.
'''
import os
from dotenv import load_dotenv

# Cargar variables del archivo .env al entorno del proceso
'''
load_dotenv() busca un archivo ".env" en el directorio actual (o en directorios padres)
y mete cada linea "CLAVE=valor" como una variable de entorno disponible via os.getenv().

En PRODUCCION (Render), las variables se configuran directamente en el panel y no hace falta .env;
load_dotenv() simplemente no hace nada si no encuentra el archivo, asi que es seguro dejarlo.
'''
load_dotenv()

'''
os.getenv() puede recibir dos parámetros: os.getenv(nombre_variable, valor_por_defecto)

si nombre_variable tiene un valor usa ese, sino usa el por defecto

'''

# === SELECCION DE PROVEEDOR DE WHATSAPP ===

# Cual proveedor usar para enviar/recibir mensajes: "meta" o "twilio".
'''
Esta es la variable CLAVE del sistema multi-provider.
- "meta": usa Meta Cloud API (Graph API + webhook handshake). Lo que tenias antes.
- "twilio": usa Twilio (SDK + webhook directo sin handshake). Util para probar.

Si la variable no esta definida, asumimos "meta" como default por compatibilidad.
.lower() asegura que no falle por mayusculas (ej: "META" o "Meta" funcionan igual).
'''
WHATSAPP_PROVIDER = os.getenv("WHATSAPP_PROVIDER", "meta").lower()


# === META / WHATSAPP CLOUD API ===

# Token de verificacion del webhook (handshake GET)
'''
Cuando Meta hace GET /whatsapp con ?hub.verify_token=XXXX, comparamos XXXX contra
este valor. Si coinciden, devolvemos el challenge. Si no, devolvemos 400.
Antes estaba HARDCODEADO en el codigo ("myaccestokensecreto"); ahora viene del .env.
'''
META_VERIFY_TOKEN = os.getenv("META_VERIFY_TOKEN")

# Token Bearer para autenticar las llamadas a Graph API (envio de mensajes)
'''
Este es DISTINTO al META_VERIFY_TOKEN. Lo usa el provider de Meta en el header
Authorization para que Meta acepte nuestros envios.
En el codigo viejo se llamaba "VERIFY_TOKEN" (nombre confuso); ahora le pusimos su nombre real.
'''
META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN")

# URL completa del endpoint de Graph API para enviar mensajes
'''
Es la URL a la que hacemos POST cuando queremos responderle al usuario.
Tiene la forma: https://graph.facebook.com/v21.0/{phone_number_id}/messages
Se configura en el .env por si en el futuro cambia la version de la API.
'''
META_API_URL = os.getenv("META_API_URL")

# ID del numero de telefono asignado por Meta
'''
No es el numero en si (ej: +54911...), es un ID interno de Meta (ej: "123456789012345").
Por ahora no lo usamos directamente, pero lo dejamos cargado para etapas futuras.
'''
META_PHONE_NUMBER_ID = os.getenv("META_PHONE_NUMBER_ID")

# Secreto de la aplicacion (App Secret). Se usa para VERIFICAR que los
# mensajes entrantes realmente los mando Meta.
'''
Es DISTINTO del META_ACCESS_TOKEN: el access token sirve para que NOSOTROS
nos autentiquemos ante Meta al ENVIAR mensajes. El App Secret sirve al reves:
para que NOSOTROS podamos confirmar que un mensaje ENTRANTE es autentico.

Se obtiene en Meta for Developers -> tu app -> Configuracion -> Basica ->
"Secreto de la aplicacion".
'''
META_APP_SECRET = os.getenv("META_APP_SECRET")

# === TWILIO ===

# Account SID de Twilio (identificador unico de tu cuenta)
'''
Se obtiene en Twilio Console (https://console.twilio.com), arriba a la derecha.
Tiene formato: "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" (siempre empieza con "AC").
Es publico en si mismo (no es secreto), pero combinado con AUTH_TOKEN da acceso total
a tu cuenta, asi que lo tratamos como secreto.
'''
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")

# Auth Token de Twilio (la "contrasena" para usar la API)
'''
Se obtiene en el mismo lugar que el SID, al lado. Es SECRETO TOTAL.
Cualquiera con SID+AUTH_TOKEN puede mandar mensajes desde tu cuenta y gastarte plata.
'''
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")

# Numero "from" de WhatsApp en Twilio (sandbox o productivo)
'''
Debe tener prefijo "whatsapp:+" seguido del numero.
- Sandbox (gratis para pruebas): "whatsapp:+14155238886" (es el numero comun del sandbox).
- Productivo: el numero que alquilaste/conectaste en Twilio.

Importante: si usas sandbox, los usuarios tienen que unirse mandando "join CODIGO" antes
de poder usar el bot. El codigo lo ves en el panel de Twilio.
'''
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM")


# === BASE DE DATOS RELACIONAL (NUEVO EN ETAPA 2) ===

# URL de conexion a la base de datos.
'''
SQLAlchemy soporta varios motores de BD; la URL le dice cual usar:
- sqlite:///./chatbot.db -> archivo local SQLite (default si no hay env var).
- postgresql://user:pass@host:5432/dbname -> Postgres real (Render).

Ventaja: el codigo de SQLAlchemy NO CAMBIA entre desarrollo y produccion,
solo cambia esta URL. Mismo modelo, mismo repositorio, todo igual.

Por que el default es SQLite:
- No requiere instalar nada (viene con Python).
- Crea un archivo local "chatbot.db" facil de ver con DB Browser for SQLite.
- Ideal para desarrollo y demos rapidas.

En Render se va a definir esta variable apuntando a Postgres.
'''
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chatbot.db")

# Normalizacion: Render manda "postgres://", SQLAlchemy quiere "postgresql://"
'''
Render entrega la URL de Postgres con el prefijo viejo "postgres://".
SQLAlchemy moderno (>= 1.4) NO acepta ese prefijo, exige "postgresql://".
Esto es un parche para que funcione sin tener que editar la URL manualmente
cada vez que Render te la regenera.
'''
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)


# === INTELIGENCIA ARTIFICIAL / RAG (NUEVO EN ETAPA 3) ===

# API Key de OpenAI. Es el "secreto" que autentica nuestras llamadas a OpenAI.
'''
Se genera en https://platform.openai.com/api-keys y empieza con "sk-...".
Es SECRETA: cualquiera con esta key puede gastar tu saldo de OpenAI.
Por eso va en .env (local) o en las env vars de Render (produccion), NUNCA en el codigo.
'''
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Modelo de EMBEDDINGS: convierte texto en vectores.
'''
text-embedding-3-small es el modelo barato y bueno de OpenAI para embeddings.
- Devuelve vectores de 1536 dimensiones (1536 numeros por texto).
- Cuesta ~USD 0.02 por millon de tokens (centavos para una tesis).
Si en el futuro quisieras mas precision, existe text-embedding-3-large (mas caro).
'''
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

# Modelo LLM: genera la respuesta final en lenguaje natural.
'''
gpt-4o-mini es el modelo chico, rapido y barato de OpenAI.
- Mas que suficiente para responder FAQ academico.
- ~6-7x mas barato que Claude Haiku.
Si despues quisieras mas calidad, se cambia este string por "gpt-4o" (mas caro).
'''
OPENAI_LLM_MODEL = os.getenv("OPENAI_LLM_MODEL", "gpt-4o-mini")

# Carpeta donde ChromaDB guarda los vectores en disco (modo local/persistente).
'''
ChromaDB en modo local guarda todo en una carpeta. La ponemos dentro de data/processed/
para que quede separada de los documentos fuente (data/raw/).
Esta carpeta esta en .gitignore: no se versiona, se regenera corriendo cargar_documentos.py.
'''
CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", "./data/processed/chroma")

# Nombre de la "coleccion" dentro de ChromaDB (similar a una "tabla" en SQL).
'''
Una coleccion agrupa vectores relacionados. Usamos una sola para todos los chunks
de la base de conocimiento de la facultad.
'''
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "conocimiento_facultad")

# Cuantos chunks (fragmentos) recuperamos por cada pregunta.
'''
"top-K": las K piezas de informacion mas parecidas a la pregunta.
- Muy pocos (K=1): podes perder contexto.
- Muchos (K=10): metes ruido y gastas mas tokens en el LLM.

K=4 fue un buen equilibrio para FAQ mientras la base tenia ~150 chunks (solo
facet_info_general.txt + las paginas principales). Al sumar los 26 subsitios de
carreras (Etapa de ingesta web, paso 3), la base paso a ~800 chunks, con muchas
paginas de "plan de estudios" de distintas carreras compitiendo entre si por
vocabulario parecido (Materia | Horas | Codigo). Con K=4 el chunk correcto a
veces queda afuera del top-K por culpa de esa competencia. K=8 le da mas margen
sin disparar demasiado el costo (cada chunk es texto chico).
'''
RAG_TOP_K = int(os.getenv("RAG_TOP_K", 8))

# === MEMORIA CONVERSACIONAL (NUEVO EN ETAPA 3) ===

# Cuantos mensajes previos recordar en cada consulta.
'''
Cuenta mensajes SUELTOS, no pares. Con 6 se recuerdan las ultimas 3 idas y
vueltas (3 del usuario + 3 del bot).
Mas memoria = el bot sigue mejor el hilo, pero cada consulta manda mas texto
a OpenAI. Para FAQ, 6 es un buen equilibrio.
'''
MEMORIA_MAX_MENSAJES = int(os.getenv("MEMORIA_MAX_MENSAJES", 6))

# Cuanto tiempo hacia atras mirar, en minutos.
'''
Si alguien escribio hace tres semanas y hoy pregunta otra cosa, ese historial
viejo NO es conversacion: es ruido que puede confundir al modelo.
Con 60 minutos solo se recuerda lo hablado en la ultima hora.
'''
MEMORIA_VENTANA_MINUTOS = int(os.getenv("MEMORIA_VENTANA_MINUTOS", 60))

# === LIMITES DE SEGURIDAD / ANTI-ABUSO (NUEVO EN ETAPA 4) ===

# Cuantos caracteres como maximo aceptamos en un mensaje entrante.
'''
Un mensaje muy largo cuesta mas embeberlo y ocupa mas lugar en el contexto
que le mandamos al LLM. Es tambien una forma simple de abuso: pegar un
bloque de texto enorme repetidamente para generar gasto.

'''
MAX_LARGO_MENSAJE = int(os.getenv("MAX_LARGO_MENSAJE", 500))

# Cuantos mensajes como maximo aceptamos de un mismo numero en la ventana de tiempo.
'''
Aunque ya verificamos que los mensajes vienen realmente de Meta (Punto 1),
un usuario REAL -o alguien con acceso al sandbox de Twilio- podria mandar
muchos mensajes seguidos, a proposito o por un error de su lado. Cada uno
dispara el pipeline completo de RAG, que cuesta dinero en OpenAI.

La ventana es DESLIZANTE, no un contador fijo que se resetea a una hora en
punto: "cuantos mensajes mando este numero en los ULTIMOS X minutos, contados
desde ahora mismo". A medida que pasa el tiempo, los mensajes viejos van
"saliendo" de la ventana solos, asi que no es un baneo permanente.

10 mensajes por minuto alcanza de sobra para una conversacion normal, incluso
rapida, pero frena un spam evidente.
'''
RATE_LIMIT_MAX_MENSAJES = int(os.getenv("RATE_LIMIT_MAX_MENSAJES", 10))

# Ventana de tiempo (en minutos) para CONTAR los mensajes y decidir si se
# dispara el limite. Ojo: esto es DISTINTO al tiempo de espera (ver mas abajo).
'''
Si esta ventana fuera larga (ej: 5 minutos), habria que mandar 10 mensajes
EN 5 MINUTOS para disparar el limite -> mucho mas dificil de alcanzar en una
conversacion normal con varias preguntas. 1 minuto detecta rafagas rapidas
sin castigar una charla normal, aunque sea con varias preguntas seguidas.
'''
RATE_LIMIT_VENTANA_MINUTOS = int(os.getenv("RATE_LIMIT_VENTANA_MINUTOS", 1))

# Cuantos minutos dura el "silencio" una vez que se activo el limite.
'''
Es DISTINTO de RATE_LIMIT_VENTANA_MINUTOS: esa ventana decide CUANDO se
dispara el limite (contando mensajes recientes); este valor decide CUANTO
TIEMPO se queda en silencio el bot despues de avisarle al usuario.

Con esto en 5, alguien que supere el limite recibe UNA advertencia que le
dice "esperá 5 minutos", y durante esos 5 minutos el bot no le contesta nada
mas, sin importar cuantos mensajes mande mientras tanto.
'''
RATE_LIMIT_COOLDOWN_MINUTOS = int(os.getenv("RATE_LIMIT_COOLDOWN_MINUTOS", 5))

# === PERFILES / MODO JARVIS (PERFIL) ===

# Numero de telefono del DUEÑO del bot (el que recibe el trato estilo JARVIS).
'''
Va en el .env y en las variables de Render, NUNCA escrito en el codigo:
es un dato personal y el repo podria ser publico.

FORMATO: igual que como llega de Meta/Twilio y como se guarda en la tabla usuarios:
codigo de pais + 9 + caracteristica + numero, sin "+" ni espacios. Ej: 5493815887766.
(Ojo: CON el 9. formatear_numero() solo se aplica al ENVIAR, no al recibir.)

Si se deja vacio, el modo JARVIS queda desactivado.
'''
NUMERO_DUENO = os.getenv("NUMERO_DUENO", "").strip()

# === AVISOS (planilla de Google) === 
# Link de la planilla de avisos publicada como CSV.
''' 
Se obtiene en Google Sheets: Archivo -> Compartir -> Publicar en la Web -> 
hoja "Avisos" -> formato CSV. Va en el .env y en las variables de Render. 
Si se deja vacio, los avisos quedan desactivados. 
''' 
AVISOS_CSV_URL = os.getenv("AVISOS_CSV_URL", "").strip() 
# Cada cuantos minutos se vuelve a descargar la planilla.
''' 
No la descargamos en cada mensaje: guardamos una copia en memoria y la renovamos 
cada X minutos. Mas bajo = los avisos aparecen antes, pero se descarga mas 
seguido. 
''' 
AVISOS_CACHE_MINUTOS = int(os.getenv("AVISOS_CACHE_MINUTOS", 5))

# === SERVIDOR ===

# Puerto donde escucha Flask
'''
Render asigna el puerto via env var PORT. Si no esta definido (corriendo local), usamos 5000.
int() convierte el string del env var a numero entero.
'''
PORT = int(os.getenv("PORT", 5000))

# Entorno (development / production)
'''
Lo usamos para decidir si activar el modo debug de Flask (muestra errores detallados)
o desactivarlo en produccion (por seguridad).
'''
FLASK_ENV = os.getenv("FLASK_ENV", "development")


# === VALIDACION DE CONFIGURACION ===

def validar_configuracion():
    '''
    Chequea que todas las variables criticas del PROVIDER ACTIVO esten definidas.

    Validacion CONDICIONAL: solo valida las variables del provider que vas a usar.
    Si usas Meta, no obligamos a tener TWILIO_AUTH_TOKEN definido (y viceversa).

    Llamar esta funcion al inicio de app.py garantiza que el servidor no levante
    si hay un problema de configuracion.
    '''
    # Primero validamos que WHATSAPP_PROVIDER tenga un valor aceptado
    if WHATSAPP_PROVIDER not in ("meta", "twilio"):
        raise ValueError(
            f"WHATSAPP_PROVIDER='{WHATSAPP_PROVIDER}' no es valido. "
            f"Aceptados: 'meta' o 'twilio'."
        )

    # Segun el provider activo, definimos que variables son obligatorias
    if WHATSAPP_PROVIDER == "meta":
        requeridas = {
            "META_VERIFY_TOKEN": META_VERIFY_TOKEN,
            "META_ACCESS_TOKEN": META_ACCESS_TOKEN,
            "META_API_URL": META_API_URL,
            "META_APP_SECRET": META_APP_SECRET,
        }
    else:  # twilio
        requeridas = {
            "TWILIO_ACCOUNT_SID": TWILIO_ACCOUNT_SID,
            "TWILIO_AUTH_TOKEN": TWILIO_AUTH_TOKEN,
            "TWILIO_WHATSAPP_FROM": TWILIO_WHATSAPP_FROM,
        }

    # Filtramos las que estan vacias o no definidas
    faltantes = [nombre for nombre, valor in requeridas.items() if not valor]

    # Si hay alguna faltante, levantamos un error con mensaje claro
    if faltantes:
        raise ValueError(
            f"Faltan variables de entorno para WHATSAPP_PROVIDER='{WHATSAPP_PROVIDER}': "
            f"{', '.join(faltantes)}. Reviza el archivo .env o las env vars de Render."
        )

    # === NUEVO EN ETAPA 3: la IA necesita la API key de OpenAI ===
    # Sin esta key no podemos embeber ni generar respuestas, asi que la exigimos.
    if not OPENAI_API_KEY:
        raise ValueError(
            "Falta OPENAI_API_KEY. La etapa 3 (RAG) la necesita para embeddings y LLM. "
            "Generala en https://platform.openai.com/api-keys y ponela en .env o en Render."
        )

    print(f"[CONFIG] Provider activo: {WHATSAPP_PROVIDER}. Variables OK.")
    print(f"[CONFIG] LLM: {OPENAI_LLM_MODEL} | Embeddings: {OPENAI_EMBEDDING_MODEL} | top-K: {RAG_TOP_K}")
