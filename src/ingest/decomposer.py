"""
decomposer.py
=================
Convierte cada DOCUMENTO_FINAL.md + ranked.json en un decomposition.json
estructurado con 6-12 secciones semánticamente separadas.

ESTRUCTURA ESPERADA:
    4_HYDRATION/XX_categoria_hydration/4_HYDRATION_XX_..._DOCUMENTO_FINAL.md
    3_RANKING/XX_categoria_ranked.json

OUTPUT:
    6_DECOMPOSITION/XX_categoria/decomposition.json

USO:
    python decomposer.py
    python decomposer.py --categoria 01_Tecnologias_Energeticas
"""

import os
import json
import time
import glob
import argparse
import re
import urllib.request
import urllib.error

# ─── CONFIGURACIÓN ────────────────────────────────────────────────────────────

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "TU_API_KEY_AQUI")
GROQ_MODEL   = "llama-3.3-70b-versatile"   # gratuito, alta calidad
GROQ_URL     = "https://api.groq.com/openai/v1/chat/completions"

BASE_DIR          = os.path.dirname(os.path.abspath(__file__))
HYDRATION_DIR     = os.path.join(BASE_DIR, "4_HYDRATION")
RANKING_DIR       = os.path.join(BASE_DIR, "3_RANKING")
DECOMPOSITION_DIR = os.path.join(BASE_DIR, "6_DECOMPOSITION")

DELAY_ENTRE_CATEGORIAS = 5   # segundos entre categorías

# Caps progresivos del documento (en caracteres) para los reintentos
DOC_CAPS = [12000, 8000, 5000]

# HARD RULE
ALLOW_NEW_URLS = False

# ─── PROMPT ───────────────────────────────────────────────────────────────────

DECOMPOSITION_PROMPT = """You are part of the ANA Research System.

Your task is to STRUCTURE an existing validated analysis into modular sections.

RULES:
- DO NOT introduce new sources
- DO NOT modify URLs
- DO NOT hallucinate
- ONLY reorganize existing knowledge
- Summary MUST be 1-2 sentences maximum (under 50 words each)
- Keywords: maximum 5 per section

OUTPUT: valid JSON only. No markdown fences. No explanation. No trailing text after the closing brace.

{{
  "category": "...",
  "sections": [
    {{
      "id": "S01",
      "title": "...",
      "summary": "1-2 sentences max.",
      "keywords": ["k1", "k2", "k3"],
      "source_refs": [0, 1]
    }}
  ]
}}

Generate between 6 and 10 sections. Each section maps to at least 1 source index (0-9).

DOCUMENT (excerpt):
{documento}

TOP 10 VALIDATED SOURCES (index 0-9):
{fuentes}

Respond with the JSON object only:"""

# ─── HELPERS ──────────────────────────────────────────────────────────────────

def llamar_gemini(prompt: str) -> str:
    """Llama a la API de Groq (compatible OpenAI) y devuelve el texto generado."""
    payload = json.dumps({
        "model": GROQ_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "max_tokens": 8192
    }).encode("utf-8")

    req = urllib.request.Request(
        GROQ_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "User-Agent": "python-requests/2.31.0"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        raise RuntimeError(f"HTTP {e.code}: {body}")


def limpiar_json(texto: str) -> str:
    """Elimina fences de markdown y extrae el bloque JSON."""
    texto = texto.strip()
    texto = re.sub(r"^```json\s*", "", texto)
    texto = re.sub(r"^```\s*",     "", texto)
    texto = re.sub(r"\s*```$",     "", texto)
    texto = texto.strip()

    # Extraer solo el bloque JSON (desde { hasta el último })
    inicio = texto.find("{")
    fin    = texto.rfind("}")
    if inicio != -1 and fin != -1 and fin > inicio:
        texto = texto[inicio:fin+1]

    return texto.strip()


def validar_refs(decomp: dict, n_fuentes: int) -> dict:
    """HARD RULE: source_refs solo puede tener índices válidos (0 a n-1)."""
    for seccion in decomp.get("sections", []):
        refs_validas = [
            r for r in seccion.get("source_refs", [])
            if isinstance(r, int) and 0 <= r < n_fuentes
        ]
        seccion["source_refs"] = refs_validas
    return decomp


def encontrar_documento_final(categoria_id: str) -> str | None:
    patron = os.path.join(HYDRATION_DIR, f"{categoria_id}_hydration", "*DOCUMENTO_FINAL.md")
    resultados = glob.glob(patron)
    if resultados:
        return resultados[0]
    patron2 = os.path.join(HYDRATION_DIR, f"*{categoria_id}*", "*DOCUMENTO_FINAL.md")
    resultados2 = glob.glob(patron2)
    return resultados2[0] if resultados2 else None


def encontrar_ranked(categoria_id: str) -> str | None:
    patron = os.path.join(RANKING_DIR, f"{categoria_id}_ranked.json")
    if os.path.exists(patron):
        return patron
    patron2 = os.path.join(RANKING_DIR, f"*{categoria_id}*ranked*.json")
    resultados = glob.glob(patron2)
    return resultados[0] if resultados else None


def listar_categorias() -> list:
    archivos = glob.glob(os.path.join(RANKING_DIR, "*_ranked.json"))
    return sorted([os.path.basename(f).replace("_ranked.json", "") for f in archivos])


def procesar_categoria(categoria_id: str) -> bool:
    print(f"\n{'='*60}")
    print(f"  Procesando: {categoria_id}")
    print(f"{'='*60}")

    # 1. Buscar archivos
    doc_path    = encontrar_documento_final(categoria_id)
    ranked_path = encontrar_ranked(categoria_id)

    if not doc_path:
        print(f"  ❌ DOCUMENTO_FINAL no encontrado para {categoria_id}")
        return False
    if not ranked_path:
        print(f"  ❌ ranked.json no encontrado para {categoria_id}")
        return False

    print(f"  📄 Documento: {os.path.relpath(doc_path, BASE_DIR)}")
    print(f"  📊 Ranking:   {os.path.relpath(ranked_path, BASE_DIR)}")

    # 2. Leer archivos
    with open(doc_path, "r", encoding="utf-8") as f:
        documento_completo = f.read()

    with open(ranked_path, "r", encoding="utf-8") as f:
        ranking_data = json.load(f)

    top10 = ranking_data.get("top_10", [])
    if not top10:
        print(f"  ❌ top_10 vacío en ranked.json")
        return False

    # 3. Formatear fuentes
    fuentes_texto = "\n".join([
        f"[{i}] {s.get('url', '')} (score:{s.get('score',0)}, corroborado:{s.get('corroboration_count',0)} IAs)"
        for i, s in enumerate(top10)
    ])

    # 4. Intentar con caps progresivos
    decomp = None
    for intento, cap in enumerate(DOC_CAPS):
        documento_cap = documento_completo[:cap]
        prompt = DECOMPOSITION_PROMPT.format(
            documento=documento_cap,
            fuentes=fuentes_texto
        )

        print(f"  🤖 Intento {intento+1}/3 (doc cap: {cap} chars)...")

        try:
            respuesta_raw = llamar_gemini(prompt)
        except Exception as e:
            print(f"  ❌ Error en Gemini: {e}")
            if intento < len(DOC_CAPS) - 1:
                time.sleep(3)
            continue

        respuesta_limpia = limpiar_json(respuesta_raw)

        try:
            decomp = json.loads(respuesta_limpia)
            print(f"  ✅ JSON válido en intento {intento+1}")
            break
        except json.JSONDecodeError as e:
            print(f"  ⚠️  JSON inválido: {e}")
            print(f"     Fragmento: {respuesta_raw[:200]}...")
            if intento < len(DOC_CAPS) - 1:
                print(f"  🔄 Reintentando con documento más corto...")
                time.sleep(3)

    if decomp is None:
        print(f"  ❌ No se pudo generar JSON válido tras {len(DOC_CAPS)} intentos")
        return False

    # 5. Post-procesado
    decomp["category"] = categoria_id
    decomp = validar_refs(decomp, len(top10))
    decomp["top_10_sources"] = top10  # embeber fuentes para el expander

    # 6. Guardar
    output_dir  = os.path.join(DECOMPOSITION_DIR, categoria_id)
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "decomposition.json")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(decomp, f, ensure_ascii=False, indent=2)

    n_secciones = len(decomp.get("sections", []))
    print(f"  ✅ {n_secciones} secciones generadas")
    print(f"  💾 {os.path.relpath(output_path, BASE_DIR)}")
    return True


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="ANA Decomposer")
    parser.add_argument("--categoria", type=str, default=None)
    args = parser.parse_args()

    if GROQ_API_KEY == "TU_API_KEY_AQUI":
        print("❌ Configurá tu GROQ_API_KEY:")
        print("   export GROQ_API_KEY='tu_clave_aqui'")
        return

    categorias = [args.categoria] if args.categoria else listar_categorias()

    if not categorias:
        print(f"❌ No se encontraron ranked.json en: {RANKING_DIR}")
        return

    print(f"📋 Categorías a procesar: {len(categorias)}")
    for c in categorias:
        print(f"   - {c}")

    exitosas, fallidas = 0, 0

    for i, categoria in enumerate(categorias):
        # Saltar si ya existe
        output_path = os.path.join(DECOMPOSITION_DIR, categoria, "decomposition.json")
        if os.path.exists(output_path):
            print(f"\n  ⏭️  Ya existe, salteando: {categoria}")
            exitosas += 1
            continue

        ok = procesar_categoria(categoria)
        if ok:
            exitosas += 1
        else:
            fallidas += 1

        if i < len(categorias) - 1:
            print(f"\n  ⏳ Esperando {DELAY_ENTRE_CATEGORIAS}s...")
            time.sleep(DELAY_ENTRE_CATEGORIAS)

    print(f"\n{'='*60}")
    print(f"  RESUMEN DECOMPOSITION")
    print(f"  ✅ Exitosas: {exitosas}")
    print(f"  ❌ Fallidas: {fallidas}")
    print(f"  📁 Output:  6_DECOMPOSITION/")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
