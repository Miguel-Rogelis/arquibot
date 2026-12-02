import math
import re
from dataclasses import dataclass, field

HORAS_ANIO = 365 * 24
MINUTOS_MES = 30 * 24 * 60
MAX_LONGITUD = 500
MAX_PROFUNDIDAD = 10
MAX_COMPONENTES = 100
MAX_REPLICAS = 50

FUNCIONES = {"serie": "serie", "series": "serie", "paralelo": "paralelo", "parallel": "paralelo",
             "kden": "kden", "k_de_n": "kden"}

AYUDA_FORMATO = ("Escribe la topología así:\n"
                 "serie(lb=99.99%, web=paralelo(99.5%, 99.5%), db=99.95%)\n"
                 "kden(2, 3, 99%)  → 3 réplicas de 99 %, se necesitan al menos 2")


class ErrorEntrada(ValueError):
    pass


def pct(a):
    return f"{a * 100:.4f} %"


def duracion(horas):
    return f"{horas:.2f} h" if horas >= 1 else f"{horas * 60:.1f} min"


@dataclass
class Nodo:
    tipo: str
    disponibilidad: float
    etiqueta: str | None = None
    hijos: list = field(default_factory=list)
    k: int = 0
    n: int = 0

    def nombre(self):
        if self.etiqueta:
            return self.etiqueta
        if self.tipo == "valor":
            return pct(self.disponibilidad)
        if self.tipo == "kden":
            return f"kden({self.k} de {self.n})"
        return f"{self.tipo}({len(self.hijos)} elementos)"


@dataclass
class Resultado:
    expresion: str
    disponibilidad: float
    desglose: list
    puntos_unicos: list
    advertencias: list

    @property
    def puntos_unicos_de_falla(self):
        return [nombre for nombre, _ in self.puntos_unicos]

    @property
    def mas_debil(self):
        return min(self.puntos_unicos, key=lambda p: p[1]) if self.puntos_unicos else None

    @property
    def caida_horas_anio(self):
        return (1 - self.disponibilidad) * HORAS_ANIO

    @property
    def caida_minutos_mes(self):
        return (1 - self.disponibilidad) * MINUTOS_MES

    @property
    def nueves(self):
        return math.inf if self.disponibilidad >= 1 else -math.log10(1 - self.disponibilidad)

    def como_texto(self):
        lineas = [
            f"- Expresión evaluada: {self.expresion}",
            f"- Disponibilidad total: {pct(self.disponibilidad)}",
            f"- Caída esperada: {duracion(self.caida_horas_anio)} al año (≈ {self.caida_minutos_mes:.1f} min al mes)",
            f"- Nueves: {self.nueves:.2f}" if math.isfinite(self.nueves) else "- Nueves: infinito (100 %)",
            "- Desglose:",
            *[f"  · {paso}" for paso in self.desglose],
            "- Puntos únicos de falla: " + (", ".join(self.puntos_unicos_de_falla) or "ninguno"),
        ]
        if self.advertencias:
            lineas.append("- Advertencias: " + " | ".join(self.advertencias))
        return "\n".join(lineas)

    def como_dict(self):
        return {"expresion": self.expresion, "disponibilidad": self.disponibilidad,
                "caida_horas_anio": round(self.caida_horas_anio, 4),
                "puntos_unicos_de_falla": self.puntos_unicos_de_falla,
                "advertencias": self.advertencias, "desglose": self.desglose}


TOKEN = re.compile(
    r"(?P<numero>-?\d+,\d+\s*%|-?\d+(?:\.\d+)?\s*%?|-?\.\d+\s*%?)"
    r"|(?P<nombre>[^\W\d][\w\-]*)"
    r"|(?P<simbolo>[(),;=])"
)


def tokenizar(texto):
    tokens, pos = [], 0
    while pos < len(texto):
        if texto[pos].isspace():
            pos += 1
            continue
        m = TOKEN.match(texto, pos)
        if not m:
            raise ErrorEntrada(f"Carácter no válido en la posición {pos + 1}: '{texto[pos]}'.")
        tokens.append((m.lastgroup, m.group(m.lastgroup), pos))
        pos = m.end()
    return tokens


class Analizador:
    def __init__(self, tokens):
        self.tokens = tokens
        self.i = 0
        self.componentes = 0
        self.advertencias = []

    def ver(self, salto=0):
        j = self.i + salto
        return self.tokens[j] if j < len(self.tokens) else (None, None, -1)

    def esperar(self, simbolo):
        _, valor, _ = self.ver()
        if valor != simbolo:
            encontrado = f"'{valor}'" if valor else "el final del texto"
            raise ErrorEntrada(f"Se esperaba '{simbolo}' pero encontré {encontrado}.")
        self.i += 1

    def expresion(self, profundidad=0):
        if profundidad > MAX_PROFUNDIDAD:
            raise ErrorEntrada(f"La topología tiene más de {MAX_PROFUNDIDAD} niveles de anidación.")
        tipo, valor, _ = self.ver()
        if tipo == "nombre" and self.ver(1)[1] == "=":
            self.i += 2
            nodo = self.expresion(profundidad)
            nodo.etiqueta = valor
            return nodo
        if tipo == "nombre":
            funcion = FUNCIONES.get(valor.lower())
            if not funcion:
                raise ErrorEntrada(f"Función desconocida '{valor}'. Usa serie(...), paralelo(...) o kden(k, n, a).")
            self.i += 1
            return self.kden(profundidad) if funcion == "kden" else self.grupo(funcion, profundidad)
        if tipo == "numero":
            self.i += 1
            return self.valor(valor)
        raise ErrorEntrada("Se esperaba un valor (99.9%) o una función (serie, paralelo, kden). " + AYUDA_FORMATO)

    def valor(self, texto):
        self.componentes += 1
        if self.componentes > MAX_COMPONENTES:
            raise ErrorEntrada(f"Máximo {MAX_COMPONENTES} componentes.")
        limpio = texto.replace(" ", "")
        es_porcentaje = limpio.endswith("%")
        numero = float(limpio.rstrip("%").replace(",", "."))
        if es_porcentaje:
            numero /= 100
        elif 1 < numero <= 100:
            self.advertencias.append(f"Interpreté {limpio} como {limpio} %.")
            numero /= 100
        if not 0 <= numero <= 1:
            raise ErrorEntrada(f"El valor {texto} está fuera de rango: la disponibilidad va de 0 a 1 (0 % a 100 %). "
                               "Si usas coma decimal escribe el porcentaje con %: 99,9%")
        if numero == 1:
            self.advertencias.append("Un componente con 100 % de disponibilidad no es realista.")
        if numero == 0:
            self.advertencias.append("Hay un componente con 0 % de disponibilidad: siempre está caído.")
        return Nodo("valor", numero)

    def argumentos(self, profundidad):
        self.esperar("(")
        args = [self.expresion(profundidad + 1)]
        while self.ver()[1] in (",", ";"):
            self.i += 1
            args.append(self.expresion(profundidad + 1))
        self.esperar(")")
        return args

    def grupo(self, funcion, profundidad):
        hijos = self.argumentos(profundidad)
        if funcion == "serie":
            a = math.prod(h.disponibilidad for h in hijos)
        else:
            a = 1 - math.prod(1 - h.disponibilidad for h in hijos)
            if len(hijos) == 1:
                self.advertencias.append("paralelo() con un solo elemento no agrega redundancia.")
        return Nodo(funcion, a, hijos=hijos)

    def entero(self, nombre):
        tipo, valor, _ = self.ver()
        if tipo != "numero" or not re.fullmatch(r"\d+", valor):
            raise ErrorEntrada(f"En kden(k, n, a), '{nombre}' debe ser un entero positivo; recibí '{valor}'.")
        self.i += 1
        return int(valor)

    def kden(self, profundidad):
        self.esperar("(")
        k = self.entero("k")
        self.esperar(",")
        n = self.entero("n")
        self.esperar(",")
        replica = self.expresion(profundidad + 1)
        self.esperar(")")
        if not 1 <= k <= n:
            raise ErrorEntrada(f"En kden(k, n, a) se necesita 1 ≤ k ≤ n; recibí k={k}, n={n}.")
        if n > MAX_REPLICAS:
            raise ErrorEntrada(f"Máximo {MAX_REPLICAS} réplicas en kden.")
        if k == n:
            self.advertencias.append(f"kden({k}, {n}) exige todas las réplicas: equivale a {n} en serie, sin redundancia.")
        p = replica.disponibilidad
        a = sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))
        return Nodo("kden", min(a, 1.0), hijos=[replica], k=k, n=n)


def desglose(nodo, pasos):
    for hijo in nodo.hijos:
        desglose(hijo, pasos)
    if nodo.tipo == "serie":
        partes = " × ".join(pct(h.disponibilidad) for h in nodo.hijos)
        pasos.append(f"{nodo.nombre()}: serie = {partes} = {pct(nodo.disponibilidad)}")
    elif nodo.tipo == "paralelo":
        partes = " · ".join(f"(1 − {pct(h.disponibilidad)})" for h in nodo.hijos)
        pasos.append(f"{nodo.nombre()}: paralelo = 1 − {partes} = {pct(nodo.disponibilidad)}")
    elif nodo.tipo == "kden":
        pasos.append(f"{nodo.nombre()}: al menos {nodo.k} de {nodo.n} réplicas de "
                     f"{pct(nodo.hijos[0].disponibilidad)} = {pct(nodo.disponibilidad)}")


def puntos_unicos(nodo, posicion=""):
    if nodo.tipo == "valor":
        return [(nodo.etiqueta or f"componente{posicion} ({pct(nodo.disponibilidad)})", nodo.disponibilidad)]
    if nodo.tipo == "serie":
        resultado = []
        for i, hijo in enumerate(nodo.hijos, 1):
            resultado += puntos_unicos(hijo, f"{posicion}.{i}" if posicion else f" {i}")
        return resultado
    if nodo.tipo == "paralelo" and len(nodo.hijos) == 1:
        return puntos_unicos(nodo.hijos[0], posicion)
    if nodo.tipo == "kden" and nodo.k == nodo.n:
        return [(f"{nodo.nombre()} (cada réplica)", nodo.hijos[0].disponibilidad)]
    return []


def calcular_disponibilidad(expresion):
    if not isinstance(expresion, str) or not expresion.strip():
        raise ErrorEntrada("La expresión está vacía. " + AYUDA_FORMATO)
    expresion = expresion.strip()
    if len(expresion) > MAX_LONGITUD:
        raise ErrorEntrada(f"La expresión supera {MAX_LONGITUD} caracteres.")
    analizador = Analizador(tokenizar(expresion))
    raiz = analizador.expresion()
    if analizador.i != len(analizador.tokens):
        sobrante = analizador.tokens[analizador.i][1]
        raise ErrorEntrada(f"Sobra texto después de la expresión, desde '{sobrante}'. "
                           "¿Faltó envolver todo en serie(...) o paralelo(...)?")
    pasos = []
    desglose(raiz, pasos)
    if not pasos:
        pasos.append(f"Un solo componente: {pct(raiz.disponibilidad)}")
    return Resultado(expresion, raiz.disponibilidad, pasos, puntos_unicos(raiz), analizador.advertencias)


INICIO_FUNCION = re.compile(r"\b(serie|series|paralelo|parallel|kden|k_de_n)\s*\(", re.IGNORECASE)
PORCENTAJE = re.compile(r"\d+(?:[.,]\d+)?\s*%")
NUMEROS_PALABRA = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8}
REPLICAS_IGUALES = re.compile(
    r"\b(\d+|dos|tres|cuatro|cinco|seis|siete|ocho)\s+"
    r"(servidores|nodos|instancias|r[eé]plicas|componentes|m[aá]quinas|servicios|microservicios|contenedores|zonas|regiones)\b",
    re.IGNORECASE)


def extraer_expresion(mensaje):
    m = INICIO_FUNCION.search(mensaje)
    if m:
        nivel = 0
        for j in range(m.end() - 1, len(mensaje)):
            if mensaje[j] == "(":
                nivel += 1
            elif mensaje[j] == ")":
                nivel -= 1
                if nivel == 0:
                    return mensaje[m.start():j + 1]
        return mensaje[m.start():]
    valores = [v.replace(" ", "") for v in PORCENTAJE.findall(mensaje)]
    en_serie = re.search(r"\bserie\b", mensaje, re.IGNORECASE) is not None
    en_paralelo = re.search(r"\bparalel", mensaje, re.IGNORECASE) is not None
    if en_serie == en_paralelo:
        return None
    funcion = "serie" if en_serie else "paralelo"
    if len(valores) >= 2:
        return f"{funcion}({', '.join(valores)})"
    m = REPLICAS_IGUALES.search(mensaje)
    if m and len(valores) == 1:
        cantidad = NUMEROS_PALABRA.get(m.group(1).lower()) or int(m.group(1))
        if 2 <= cantidad <= MAX_REPLICAS:
            return f"{funcion}({', '.join([valores[0]] * cantidad)})"
    return None
