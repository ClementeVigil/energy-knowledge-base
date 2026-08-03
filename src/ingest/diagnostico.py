"""
diagnostico.py
==================
Diagnostica el estado de los documentos en 7_SOURCE_EXPANSION.
No consume API. Corre en segundos.

Detecta:
  1. Secciones truncadas (texto cortado a mitad de oración)
  2. Secciones con error explícito del generador
  3. Documentos demasiado cortos (probable fallo de generación)
  4. DOIs sospechosos en decomposition.json

USO:
    python diagnostico.py
    python diagnostico.py --categoria 01_Tecnologias_Energeticas
    python diagnostico.py --verbose   (muestra detalle de cada problema)

OUTPUT:
    Reporte en consola + ANA_diagnostico_reporte.md
"""

import os
import json
import re
import glob
import argparse
from datetime import datetime

# ─── CONFIGURACIÓN ────────────────────────────────────────────────────────────

BASE_DIR          = os.path.dirname(os.path.abspath(__file__))
EXPANSION_DIR     = os.path.join(BASE_DIR, "7_SOURCE_EXPANSION")
DECOMPOSITION_DIR = os.path.join(BASE_DIR, "6_DECOMPOSITION")
REPORTE_PATH      = os.path.join(BASE_DIR, "ANA_diagnostico_reporte.md")

# Umbral mínimo de caracteres por documento (debajo = sospechoso)
MIN_CHARS_POR_DOC = {
    "01_academic":  2000,
    "02_dataset":   800,
    "03_insights":  800,
    "04_qa":        1000,
    "05_explainer": 800,
    "06_policy":    800,
    "07_industry":  800,
    "08_risks":     600,
    "09_future":    600,
    "10_summary":   600,
}

# Documentos esperados por categoría
DOCS_ESPERADOS = [
    "01_academic", "02_dataset", "03_insights", "04_qa", "05_explainer",
    "06_policy", "07_industry", "08_risks", "09_future", "10_summary"
]

# Patrones de DOI sospechoso
PATRON_DOI_SOSPECHOSO = re.compile(
    r'(\.0{4,}|\.1{4,}|\.123456|\.000001|\.999999|\.12345[^0-9]|\.00000[^1])',
    re.IGNORECASE
)

# Indicadores de truncado — texto que termina de forma abrupta
INDICADORES_TRUNCADO = [
    r'The enhanced cost-\s*$',           # caso exacto visto en 01_academic
    r'\w+\s*-\s*$',                       # termina en guión medio
    r'[a-z]{3,}\s*$',                     # termina en palabra minúscula sin punto
    r',\s*$',                             # termina en coma
    r':\s*$',                             # termina en dos puntos
    r'\band\s*$',                         # termina en "and"
    r'\bthe\s*$',                         # termina en "the"
    r'\bof\s*$',                          # termina en "of"
    r'\bfor\s*$',                         # termina en "for"
    r'\ba\s*$',                           # termina en "a"
    r'\bin\s*$',                          # termina en "in"
]

PATRON_ERROR_GENERADOR = re.compile(
    r'\*Error generando esta sección\.\*',
    re.IGNORECASE
)

# ─── FUNCIONES DE ANÁLISIS ────────────────────────────────────────────────────

def detectar_truncado(contenido: str) -> list:
    """
    Detecta secciones potencialmente truncadas.
    Busca párrafos que terminen de forma abrupta.
    Retorna lista de (descripción, fragmento).
    """
    problemas = []

    # Dividir en bloques por sección (## header)
    bloques = re.split(r'\n(?=##\s)', contenido)

    for bloque in bloques:
        if len(bloque.strip()) < 50:
            continue

        # Título del bloque para referencia
        titulo_match = re.match(r'##\s+(.+)', bloque.strip())
        titulo = titulo_match.group(1)[:60] if titulo_match else "[sin título]"

        # Tomar las últimas 3 líneas no vacías del bloque
        lineas = [l for l in bloque.strip().split('\n') if l.strip()]
        if not lineas:
            continue
        ultima_linea = lineas[-1].strip()

        for patron in INDICADORES_TRUNCADO:
            if re.search(patron, ultima_linea, re.IGNORECASE):
                fragmento = ultima_linea[:120]
                problemas.append((
                    f"Sección '{titulo}' — posible truncado",
                    fragmento
                ))
                break  # un problema por bloque es suficiente

    return problemas


def analizar_documento(path: str, doc_id: str) -> dict:
    """Analiza un documento .md y retorna su diagnóstico."""
    resultado = {
        "path": path,
        "doc_id": doc_id,
        "existe": True,
        "chars": 0,
        "muy_corto": False,
        "errores_generador": 0,
        "truncados": [],
        "ok": True,
        "problemas": []
    }

    try:
        with open(path, "r", encoding="utf-8") as f:
            contenido = f.read()
    except Exception as e:
        resultado["ok"] = False
        resultado["problemas"].append(f"No se pudo leer el archivo: {e}")
        return resultado

    resultado["chars"] = len(contenido)

    # Chequeo 1: tamaño mínimo
    min_chars = MIN_CHARS_POR_DOC.get(doc_id, 500)
    if resultado["chars"] < min_chars:
        resultado["muy_corto"] = True
        resultado["ok"] = False
        resultado["problemas"].append(
            f"Muy corto: {resultado['chars']} chars (mínimo esperado: {min_chars})"
        )

    # Chequeo 2: errores explícitos del generador
    errores = len(PATRON_ERROR_GENERADOR.findall(contenido))
    if errores > 0:
        resultado["errores_generador"] = errores
        resultado["ok"] = False
        resultado["problemas"].append(
            f"Contiene {errores} sección(es) con error de generación"
        )

    # Chequeo 3: truncado
    truncados = detectar_truncado(contenido)
    if truncados:
        resultado["truncados"] = truncados
        resultado["ok"] = False
        for desc, frag in truncados:
            resultado["problemas"].append(f"Truncado — {desc}: «{frag}»")

    return resultado


def analizar_dois(decomp_path: str) -> list:
    """Detecta DOIs sospechosos en decomposition.json."""
    sospechosos = []
    try:
        with open(decomp_path, "r", encoding="utf-8") as f:
            decomp = json.load(f)
    except Exception as e:
        return [f"No se pudo leer decomposition.json: {e}"]

    for fuente in decomp.get("top_10_sources", []):
        url = fuente.get("url", "")
        if "doi.org" in url and PATRON_DOI_SOSPECHOSO.search(url):
            score = fuente.get("score", "?")
            sospechosos.append(f"{url}  (score: {score})")

    return sospechosos


def analizar_categoria(categoria_id: str, verbose: bool = False) -> dict:
    """Analiza todos los documentos de una categoría."""
    cat_dir      = os.path.join(EXPANSION_DIR, categoria_id)
    decomp_path  = os.path.join(DECOMPOSITION_DIR, categoria_id, "decomposition.json")

    resultado = {
        "categoria":        categoria_id,
        "docs_encontrados": 0,
        "docs_faltantes":   [],
        "docs_con_problemas": [],
        "docs_ok":          0,
        "dois_sospechosos": [],
        "resumen":          ""
    }

    # Docs faltantes
    for doc_id in DOCS_ESPERADOS:
        path = os.path.join(cat_dir, f"{doc_id}.md")
        if not os.path.exists(path):
            resultado["docs_faltantes"].append(doc_id)
        else:
            resultado["docs_encontrados"] += 1

    # Análisis de cada doc existente
    for doc_id in DOCS_ESPERADOS:
        path = os.path.join(cat_dir, f"{doc_id}.md")
        if not os.path.exists(path):
            continue
        diag = analizar_documento(path, doc_id)
        if diag["ok"]:
            resultado["docs_ok"] += 1
        else:
            resultado["docs_con_problemas"].append(diag)

    # DOIs sospechosos
    if os.path.exists(decomp_path):
        resultado["dois_sospechosos"] = analizar_dois(decomp_path)

    # Resumen
    total   = len(DOCS_ESPERADOS)
        
    faltantes = len(resultado["docs_faltantes"])
    problemas = len(resultado["docs_con_problemas"])
    ok        = resultado["docs_ok"]

    if faltantes == 0 and problemas == 0:
        resultado["resumen"] = "✅ OK"
    elif faltantes > 0 and problemas == 0:
        resultado["resumen"] = f"⚠️  {faltantes} docs faltantes"
    elif faltantes == 0 and problemas > 0:
        resultado["resumen"] = f"⚠️  {problemas} docs con problemas"
    else:
        resultado["resumen"] = f"❌ {faltantes} faltantes + {problemas} con problemas"

    return resultado


# ─── GENERADOR DE REPORTE ─────────────────────────────────────────────────────

def generar_reporte_md(resultados: list) -> str:
    """Genera el reporte completo en formato markdown."""
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
    lineas = [
        f"# ANA Diagnóstico — Reporte",
        f"Generado: {ahora}",
        f"",
        f"---",
        f"",
    ]

    # Resumen global
    total_cats    = len(resultados)
    cats_ok       = sum(1 for r in resultados if r["resumen"].startswith("✅"))
    total_docs_problema = sum(len(r["docs_con_problemas"]) for r in resultados)
    total_faltantes     = sum(len(r["docs_faltantes"]) for r in resultados)
    total_dois          = sum(len(r["dois_sospechosos"]) for r in resultados)

    lineas += [
        f"## Resumen Global",
        f"",
        f"| Métrica | Valor |",
        f"|---------|-------|",
        f"| Categorías analizadas | {total_cats} |",
        f"| Categorías sin problemas | {cats_ok} |",
        f"| Documentos con problemas | {total_docs_problema} |",
        f"| Documentos faltantes | {total_faltantes} |",
        f"| DOIs sospechosos | {total_dois} |",
        f"",
        f"---",
        f"",
        f"## Detalle por Categoría",
        f"",
    ]

    for r in resultados:
        lineas.append(f"### {r['categoria']}  —  {r['resumen']}")
        lineas.append(f"")
        lineas.append(f"Docs encontrados: {r['docs_encontrados']}/10")

        if r["docs_faltantes"]:
            lineas.append(f"")
            lineas.append(f"**Docs faltantes:** {', '.join(r['docs_faltantes'])}")

        if r["docs_con_problemas"]:
            lineas.append(f"")
            lineas.append(f"**Docs con problemas:**")
            for diag in r["docs_con_problemas"]:
                lineas.append(f"")
                lineas.append(f"- `{diag['doc_id']}.md` ({diag['chars']} chars)")
                for prob in diag["problemas"]:
                    lineas.append(f"  - {prob}")

        if r["dois_sospechosos"]:
            lineas.append(f"")
            lineas.append(f"**DOIs sospechosos:**")
            for doi in r["dois_sospechosos"]:
                lineas.append(f"  - {doi}")

        lineas.append(f"")
        lineas.append(f"---")
        lineas.append(f"")

    # Lista de regeneración sugerida
    lineas.append(f"## Lista de Regeneración Sugerida")
    lineas.append(f"")
    lineas.append(f"Comandos para regenerar solo los documentos con problemas:")
    lineas.append(f"")
    lineas.append(f"```bash")
    for r in resultados:
        for diag in r["docs_con_problemas"]:
            lineas.append(
                f"python source_expander.py "
                f"--categoria {r['categoria']} "
                f"--doc {diag['doc_id']} --forzar"
            )
        for doc_id in r["docs_faltantes"]:
            lineas.append(
                f"python source_expander.py "
                f"--categoria {r['categoria']} "
                f"--doc {doc_id} --forzar"
            )
    lineas.append(f"```")

    return "\n".join(lineas)


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="ANA Diagnóstico — sin API")
    parser.add_argument("--categoria", type=str, default=None,
                        help="Analizar solo esta categoría")
    parser.add_argument("--verbose", action="store_true",
                        help="Mostrar detalle completo de cada problema")
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print(f"  ANA Diagnóstico — 7_SOURCE_EXPANSION")
    print(f"{'='*60}")

    # Detectar categorías
    if args.categoria:
        categorias = [args.categoria]
    else:
        categorias = sorted([
            os.path.basename(p)
            for p in glob.glob(os.path.join(EXPANSION_DIR, "*"))
            if os.path.isdir(p)
        ])

    if not categorias:
        print(f"❌ No se encontraron categorías en: {EXPANSION_DIR}")
        return

    print(f"  Categorías a analizar: {len(categorias)}")
    print()

    resultados = []

    for categoria in categorias:
        r = analizar_categoria(categoria, verbose=args.verbose)
        resultados.append(r)

        # Consola
        estado = r["resumen"]
        print(f"  {estado:<30} {categoria}")

        if args.verbose:
            if r["docs_faltantes"]:
                print(f"    Faltantes: {', '.join(r['docs_faltantes'])}")
            for diag in r["docs_con_problemas"]:
                print(f"    [{diag['doc_id']}] {diag['chars']} chars")
                for prob in diag["problemas"]:
                    print(f"      → {prob}")
            for doi in r["dois_sospechosos"]:
                print(f"    ⚠️  DOI sospechoso: {doi}")

    # Totales
    total_problemas = sum(len(r["docs_con_problemas"]) for r in resultados)
    total_faltantes = sum(len(r["docs_faltantes"]) for r in resultados)
    total_dois      = sum(len(r["dois_sospechosos"]) for r in resultados)

    print(f"\n{'─'*60}")
    print(f"  Documentos con problemas:  {total_problemas}")
    print(f"  Documentos faltantes:      {total_faltantes}")
    print(f"  DOIs sospechosos:          {total_dois}")
    print(f"{'─'*60}")

    # Guardar reporte
    reporte = generar_reporte_md(resultados)
    with open(REPORTE_PATH, "w", encoding="utf-8") as f:
        f.write(reporte)

    print(f"\n  📄 Reporte guardado en: ANA_diagnostico_reporte.md")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
