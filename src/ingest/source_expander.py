"""
source_expander.py
=========================
Genera 10 documentos .md por categoría para NotebookLM.
Approach: procesa SECCIÓN POR SECCIÓN para evitar truncado.

MEJORAS v2:
  - Rate limiting inteligente: lee el tiempo de espera del propio error de Groq
  - 09_future: razona desde tendencias presentes cuando no hay proyecciones explícitas
  - Contexto rico: incluye extracto del DOCUMENTO_FINAL para preservar cifras y datos
  - Foco en RRII: dependencias entre estados, vectores de conflicto/cooperación
  - Idioma automático: español si el título de la categoría es en español, inglés si no

INPUT:
    6_DECOMPOSITION/XX_categoria/decomposition.json
    4_HYDRATION/XX_categoria_hydration/DOCUMENTO_FINAL.md  (enriquecimiento)

OUTPUT:
    7_SOURCE_EXPANSION/XX_categoria/
        01_academic.md
        02_dataset.md
        03_insights.md
        04_qa.md
        05_explainer.md
        06_policy.md
        07_industry.md
        08_risks.md
        09_future.md
        10_summary.md

USO:
    python source_expander.py
    python source_expander.py --categoria 01_Tecnologias_Energeticas
    python source_expander.py --categoria 01_Tecnologias_Energeticas --doc 09_future
    python source_expander.py --categoria 01_Tecnologias_Energeticas --doc 09_future --forzar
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
GROQ_MODEL   = "llama-3.3-70b-versatile"
GROQ_URL     = "https://api.groq.com/openai/v1/chat/completions"

BASE_DIR          = os.path.dirname(os.path.abspath(__file__))
DECOMPOSITION_DIR = os.path.join(BASE_DIR, "6_DECOMPOSITION")
EXPANSION_DIR     = os.path.join(BASE_DIR, "7_SOURCE_EXPANSION")
HYDRATION_DIR     = os.path.join(BASE_DIR, "4_HYDRATION")

# Delays base — el rate limiter inteligente los puede sobrescribir
DELAY_ENTRE_SECCIONES  = 4    # segundos entre llamadas API
DELAY_ENTRE_DOCS       = 5    # segundos entre documentos
DELAY_ENTRE_CATEGORIAS = 10   # segundos entre categorías
MAX_REINTENTOS         = 4    # reintentos por sección
BACKOFF_BASE           = 20   # segundos base de backoff (x intento)

# Cuántos caracteres del DOCUMENTO_FINAL incluir como contexto
DOC_FINAL_CONTEXT_CHARS = 5000

# HARD RULE
ALLOW_NEW_URLS = False

# ─── DETECCIÓN DE IDIOMA ──────────────────────────────────────────────────────

# Palabras clave en español que identifican una categoría hispanoparlante
PALABRAS_ES = {
    "tecnologias", "tecnología", "infraestructura", "mercados", "empresas",
    "industria", "politica", "regulacion", "finanzas", "inversion",
    "transicion", "datos", "ecosistema", "innovacion", "geopolitica",
    "expertos", "redes", "consumo", "demanda", "energia", "energetica",
    "energetico", "energeticas", "energeticos"
}

def detectar_idioma(categoria_id: str, secciones: list) -> str:
    """
    Detecta si la categoría es en español o inglés.
    Retorna 'es' o 'en'.
    """
    texto = categoria_id.lower().replace("_", " ")
    for palabra in PALABRAS_ES:
        if palabra in texto:
            return "es"
    # También chequear títulos de secciones
    for s in secciones[:3]:
        titulo = s.get("title", "").lower()
        for palabra in PALABRAS_ES:
            if palabra in titulo:
                return "es"
    return "en"

# ─── PROMPTS ─────────────────────────────────────────────────────────────────
#
# Cada documento tiene:
#   instruccion_intro:   bloque inicial del doc (opcional)
#   instruccion_seccion: prompt para UNA sección (itera)
#   instruccion_cierre:  bloque final (opcional)
#
# Variables disponibles en los prompts:
#   {category}, {titulo}, {summary}, {keywords},
#   {fuentes_seccion}, {todas_fuentes}, {titulos_secciones},
#   {n_fuentes}, {contexto_doc}, {lang_instruction}
#
# lang_instruction se inyecta automáticamente según idioma detectado.

LANG_INSTRUCTION_ES = (
    "IMPORTANTE: Responde SIEMPRE en español. "
    "Este es un documento de investigación en español sobre energía y relaciones internacionales."
)
LANG_INSTRUCTION_EN = (
    "IMPORTANT: Always respond in English. "
    "This is an English-language energy and international relations research document."
)

DOCUMENTOS = [

    # ── 01 ACADEMIC ──────────────────────────────────────────────────────────
    {
        "id": "01_academic",
        "nombre": "Academic Format",

        "instruccion_intro": """{lang_instruction}

Write a formal ACADEMIC ABSTRACT and INTRODUCTION for the following energy research category.
Style: formal, third person, academic register.
Focus: implications for international relations, state dependencies, geopolitical vectors.
Max 220 words total. Write only the Abstract and Introduction paragraphs, no section headers.

Category: {category}
Sections covered: {titulos_secciones}
Validated sources available: {n_fuentes}

Analytical context from validated document (use data from here):
{contexto_doc}
""",

        "instruccion_seccion": """{lang_instruction}

Write a formal ACADEMIC SECTION for an energy and international relations research paper.
Style: formal, third person. Cite sources inline as [URL].

RULES:
- Use ONLY the provided source URLs. Do NOT introduce new links.
- When the analytical context contains specific figures, statistics or data relevant to
  this section, USE them — they are validated data.
- Focus on IR implications: state interdependencies, power shifts, supply chain risks,
  conflict/cooperation vectors.
- 250–400 words.

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources for this section:
{fuentes_seccion}

All validated sources:
{todas_fuentes}

Analytical context (validated data — use relevant figures):
{contexto_doc}

Write the section now. Start with ## {titulo}
""",

        "instruccion_cierre": """{lang_instruction}

Write a formal CONCLUSIONS section and REFERENCES list for this academic paper.
Category: {category}
Key sections covered: {titulos_secciones}

Conclusions: 120–160 words. Emphasize IR implications and strategic outlook.

References: list ALL provided validated URLs in academic format.
Use ONLY these URLs — no new ones:
{todas_fuentes}

Write ## Conclusions followed by ## References
"""
    },

    # ── 02 DATASET ───────────────────────────────────────────────────────────
    {
        "id": "02_dataset",
        "nombre": "Dataset Format",

        "instruccion_intro": """{lang_instruction}

Write a brief DATASET DOCUMENT header.
Include: document title, category name, purpose (1 sentence),
and a note that all data comes from validated sources.
Category: {category}
Max 60 words.
""",

        "instruccion_seccion": """{lang_instruction}

Extract STRUCTURED DATA from the following energy research section.
Create a markdown table with metrics, figures, statistics, or key facts.
Cite the source URL next to each data point.

If the analytical context contains quantitative data for this section, extract it.
If no quantitative data is available anywhere, write a single row:
| Metric | Value | Source |
| N/A    | Not quantified in validated sources | — |

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources:
{fuentes_seccion}

Analytical context (extract numbers from here if relevant):
{contexto_doc}

Write ## {titulo} followed by the markdown table.
""",

        "instruccion_cierre": None
    },

    # ── 03 INSIGHTS ──────────────────────────────────────────────────────────
    {
        "id": "03_insights",
        "nombre": "Bullet Insights",

        "instruccion_intro": """{lang_instruction}

Write a one-line title and a 2-sentence intro for a BULLET INSIGHTS document.
Category: {category}
Max 45 words.
""",

        "instruccion_seccion": """{lang_instruction}

Generate BULLET INSIGHTS for the following energy and IR research section.
Rules:
- 5 to 7 bullet points
- Each bullet must be specific — use data, figures or concrete facts when available
- End each bullet with [source: URL] using only the provided URLs
- At least 2 bullets must address IR implications (state power, dependencies, geopolitics)
- Start each bullet with an action verb or a key concept

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources:
{fuentes_seccion}

Analytical context (use concrete data from here):
{contexto_doc}

Write ## {titulo} followed by the bullet list.
""",

        "instruccion_cierre": None
    },

    # ── 04 Q&A ───────────────────────────────────────────────────────────────
    {
        "id": "04_qa",
        "nombre": "Q&A Format",

        "instruccion_intro": """{lang_instruction}

Write a title and brief intro (2 sentences) for a Q&A document on energy and
international relations research.
Category: {category}
Max 45 words.
""",

        "instruccion_seccion": """{lang_instruction}

Generate a Q&A BLOCK for the following energy and IR research section.
Rules:
- 5 question-answer pairs
- Questions must be specific and answerable from the sources or analytical context
- Each answer must reference at least one source URL from the provided list
- Mix question types: factual, analytical, comparative, IR-focused
- At least 2 questions must address geopolitical or IR dimensions
- Format strictly:
  **Q:** [question]
  **A:** [answer] [source: URL]

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources:
{fuentes_seccion}

Analytical context:
{contexto_doc}

Write ## {titulo} followed by the 5 Q&A pairs.
""",

        "instruccion_cierre": None
    },

    # ── 05 EXPLAINER ─────────────────────────────────────────────────────────
    {
        "id": "05_explainer",
        "nombre": "Explainer Format",

        "instruccion_intro": """{lang_instruction}

Write a compelling INTRO for an explainer document on energy and IR research.
Style: engaging, accessible to an intelligent non-expert (think: undergraduate IR student).
Category: {category}
Write a title + 2-sentence hook. Max 55 words.
""",

        "instruccion_seccion": """{lang_instruction}

Write an EXPLAINER SECTION for an intelligent non-expert reader (IR student or analyst).
Structure:
1. Hook sentence — why this matters for international relations
2. Main explanation — use analogies if helpful, avoid unexplained jargon
3. Concrete example or data point from the analytical context
4. Key takeaway in 1 sentence
5. Source: "According to [domain name], ..."

Use ONLY the provided source URLs. Do not fabricate.

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources:
{fuentes_seccion}

Analytical context:
{contexto_doc}

Write ## {titulo} followed by the explainer content (160–260 words).
""",

        "instruccion_cierre": None
    },

    # ── 06 POLICY ────────────────────────────────────────────────────────────
    {
        "id": "06_policy",
        "nombre": "Policy Format",

        "instruccion_intro": """{lang_instruction}

Write a POLICY DOCUMENT header and executive context paragraph.
Category: {category}
Sections covered: {titulos_secciones}
Style: formal policy language, oriented toward decision-makers and IR analysts.
Max 110 words.
""",

        "instruccion_seccion": """{lang_instruction}

Write a POLICY ANALYSIS block for the following energy section.
Structure:
- **Policy Context** (1–2 sentences): what is at stake for states and multilateral actors
- **Key Instruments** (bullet list): policy tools mentioned or implied in sources
- **Challenges for policymakers** (bullet list): include geopolitical frictions if relevant
- **Recommendations** (2–3 actionable points): grounded in validated data

Cite sources where relevant using only the provided URLs.
Use data from the analytical context when available.

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources:
{fuentes_seccion}

Analytical context:
{contexto_doc}

Write ## {titulo} followed by the policy analysis.
""",

        "instruccion_cierre": None
    },

    # ── 07 INDUSTRY ──────────────────────────────────────────────────────────
    {
        "id": "07_industry",
        "nombre": "Industry Format",

        "instruccion_intro": """{lang_instruction}

Write an INDUSTRY ANALYSIS document header.
Category: {category}
Include: title, 2-sentence market context, and scope statement.
Max 90 words.
""",

        "instruccion_seccion": """{lang_instruction}

Write an INDUSTRY ANALYSIS block for the following energy section.
Cover:
- Key industry players or sectors mentioned (companies, state actors, consortia)
- Market trends and cost dynamics — use figures from analytical context when available
- Business opportunities and investment signals
- Risks and competitive dynamics
- IR angle: which states are gaining or losing ground in this industry segment

Style: professional, market-oriented. Use business language.
Cite sources with only the provided URLs.

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources:
{fuentes_seccion}

Analytical context:
{contexto_doc}

Write ## {titulo} followed by the industry analysis (160–260 words).
""",

        "instruccion_cierre": None
    },

    # ── 08 RISKS ─────────────────────────────────────────────────────────────
    {
        "id": "08_risks",
        "nombre": "Risks Format",

        "instruccion_intro": """{lang_instruction}

Write a RISK ANALYSIS document header.
Category: {category}
Include: title, purpose statement, and risk rating legend (High / Medium / Low).
Max 65 words.
""",

        "instruccion_seccion": """{lang_instruction}

Write a RISK ANALYSIS block for the following energy section.
For each risk, provide a rating (High / Medium / Low) based only on source evidence
or analytical context. Do NOT invent risks without basis.

Format as a markdown table:
| Risk Type | Description | Rating | Source |
|-----------|-------------|--------|--------|

Cover at minimum:
- Technical risk
- Economic / financial risk
- Geopolitical / regulatory risk
- Environmental / social risk

Use ONLY the provided source URLs.

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources:
{fuentes_seccion}

Analytical context:
{contexto_doc}

Write ## {titulo} followed by the risk table.
""",

        "instruccion_cierre": None
    },

    # ── 09 FUTURE ────────────────────────────────────────────────────────────
    {
        "id": "09_future",
        "nombre": "Future Outlook",

        "instruccion_intro": """{lang_instruction}

Write a FUTURE OUTLOOK document header.
Category: {category}
Include: title, 2-sentence framing of why future projections matter for
international relations and strategic planning in this topic.
Max 70 words.
""",

        "instruccion_seccion": """{lang_instruction}

Write a FUTURE OUTLOOK block for the following energy and IR section.

CRITICAL RULES:
1. If the validated sources contain EXPLICIT projections → use them and cite the URL.
2. If the sources contain TREND DATA but no explicit projection → REASON from the
   trend to a projection. Mark it clearly as: [Inferencia analítica basada en tendencia]
   or [Analytical inference from trend data].
3. If the sources contain NO relevant data for a horizon → write a 1-sentence
   explanation of WHY that horizon is uncertain or undetermined, based on what
   the sources do say. Do NOT write "Not available in source" alone — always explain.
4. NEVER fabricate figures. If you infer, say so explicitly.
5. Always consider IR implications: how does this projection affect state
   dependencies, supply chains, or conflict/cooperation vectors?

Structure for each time horizon:
- **Short term (1–3 years):** [projection or reasoned inference + IR implication]
- **Medium term (3–10 years):** [projection or reasoned inference + IR implication]
- **Long term (10+ years):** [structural outlook or uncertainty explanation + IR implication]

Section: {titulo}
Summary: {summary}
Keywords: {keywords}

Assigned sources:
{fuentes_seccion}

Analytical context (use trend data from here to build reasoned projections):
{contexto_doc}

Write ## {titulo} followed by the three time horizons.
""",

        "instruccion_cierre": None
    },

    # ── 10 SUMMARY ───────────────────────────────────────────────────────────
    {
        "id": "10_summary",
        "nombre": "Executive Summary",
        "instruccion_intro":  None,
        "instruccion_seccion": None,

        "instruccion_cierre": """{lang_instruction}

Write a comprehensive EXECUTIVE SUMMARY for a senior IR analyst or decision-maker.

Structure:
1. **Overview** (3–4 sentences): what this energy category covers and why it matters
   for international relations.
2. **Key Findings** — one finding per section listed below (max 2 sentences each).
   Use concrete data where available from the analytical context.
3. **Top 3 Strategic Implications for IR** (numbered): focus on state power,
   dependencies, conflict/cooperation vectors, supply chain risks.
4. **Most Important Sources** — top 3 URLs with a one-line description each.

Sections and summaries:
{titulos_y_summaries}

Top 3 sources:
{top3_fuentes}

Analytical context (use concrete data from here):
{contexto_doc}

Category: {category}
Keep total under 850 words.
"""
    },
]

# ─── API HELPERS ──────────────────────────────────────────────────────────────

def extraer_tiempo_espera(error_body: str) -> float:
    """
    Lee el tiempo de espera sugerido por Groq en el mensaje de error.
    Ejemplo: "Please try again in 3.94s" → 3.94
    Retorna None si no lo encuentra.
    """
    match = re.search(r'try again in ([\d.]+)s', error_body)
    if match:
        return float(match.group(1)) + 1.0  # +1s de margen
    return None


def llamar_groq(prompt: str) -> str:
    """Llama a la API de Groq y devuelve el texto generado."""
    payload = json.dumps({
        "model": GROQ_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 4096
    }).encode("utf-8")

    req = urllib.request.Request(
        GROQ_URL,
        data=payload,
        headers={
            "Content-Type":  "application/json",
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "User-Agent":    "ANA-Research/2.0"
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]


def llamar_groq_con_retry(prompt: str, label: str) -> str | None:
    """
    Llama a Groq con reintentos inteligentes.
    En caso de rate limit (429), lee el tiempo de espera del propio error
    y espera exactamente ese tiempo antes de reintentar.
    """
    for intento in range(MAX_REINTENTOS):
        try:
            return llamar_groq(prompt)

        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8")
            if e.code == 429:
                # Rate limit: leer tiempo sugerido por Groq
                espera = extraer_tiempo_espera(body)
                if espera is None:
                    espera = BACKOFF_BASE * (intento + 1)
                print(f"      ⏳ Rate limit [{label}] — esperando {espera:.1f}s "
                      f"(intento {intento+1}/{MAX_REINTENTOS})")
                time.sleep(espera)
            else:
                print(f"      ⚠️  HTTP {e.code} [{label}] intento {intento+1}/{MAX_REINTENTOS}: "
                      f"{body[:200]}")
                if intento < MAX_REINTENTOS - 1:
                    time.sleep(BACKOFF_BASE * (intento + 1))

        except Exception as e:
            print(f"      ⚠️  Error [{label}] intento {intento+1}/{MAX_REINTENTOS}: {e}")
            if intento < MAX_REINTENTOS - 1:
                time.sleep(BACKOFF_BASE * (intento + 1))

    print(f"      ❌ Falló definitivamente: [{label}] tras {MAX_REINTENTOS} intentos")
    return None

# ─── HELPERS DE FORMATO ───────────────────────────────────────────────────────

def filtrar_urls_validas(texto: str, urls_validas: set) -> str:
    """HARD RULE: marca URLs no validadas con una advertencia visible."""
    patron = r'https?://[^\s\)\]\,\"\'<>\n]+'
    def reemplazar(match):
        url = match.group(0).rstrip("/.,;)")
        if any(url in v or v in url for v in urls_validas):
            return match.group(0)
        return f"[URL_NO_VALIDADA: {match.group(0)}]"
    return re.sub(patron, reemplazar, texto)


def formatear_fuentes_seccion(refs: list, top10: list) -> str:
    lineas = []
    for r in refs:
        if isinstance(r, int) and r < len(top10):
            s = top10[r]
            lineas.append(f"  [{r}] {s.get('url','')} ({s.get('domain','')})")
    return "\n".join(lineas) if lineas else "  — Ver fuentes generales del documento"


def formatear_todas_fuentes(top10: list) -> str:
    return "\n".join([
        f"  [{i}] {s.get('url','')} — {s.get('domain','')} (score:{s.get('score',0)})"
        for i, s in enumerate(top10)
    ])


def header_md(categoria_id: str, doc_info: dict, n_fuentes: int) -> str:
    from datetime import datetime
    return (
        f"---\n"
        f"categoria: {categoria_id}\n"
        f"documento: {doc_info['id']}\n"
        f"tipo: {doc_info['nombre']}\n"
        f"generado: source_expander.py\n"
        f"fecha: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        f"fuentes_validadas: {n_fuentes}\n"
        f"---\n\n"
    )


def cargar_contexto_doc_final(categoria_id: str) -> str:
    """
    Carga un extracto del DOCUMENTO_FINAL.md de la categoría.
    Retorna string vacío si no lo encuentra (no es bloqueante).
    """
    patron = os.path.join(
        HYDRATION_DIR,
        f"{categoria_id}_hydration",
        "*DOCUMENTO_FINAL.md"
    )
    resultados = glob.glob(patron)
    if not resultados:
        # Intento alternativo con patrón más amplio
        patron2 = os.path.join(HYDRATION_DIR, f"*{categoria_id}*", "*DOCUMENTO_FINAL.md")
        resultados = glob.glob(patron2)

    if not resultados:
        return ""

    try:
        with open(resultados[0], "r", encoding="utf-8") as f:
            contenido = f.read()
        # Saltar el bloque YAML del header si existe
        if contenido.startswith("---"):
            fin_yaml = contenido.find("---", 3)
            if fin_yaml != -1:
                contenido = contenido[fin_yaml+3:].strip()
        return contenido[:DOC_FINAL_CONTEXT_CHARS]
    except Exception as e:
        print(f"  ⚠️  No se pudo leer DOCUMENTO_FINAL: {e}")
        return ""

# ─── GENERADORES ──────────────────────────────────────────────────────────────

def generar_documento_por_secciones(
    categoria_id: str,
    doc_info: dict,
    decomp: dict,
    top10: list,
    urls_validas: set,
    idioma: str,
    contexto_doc: str
) -> str | None:
    """
    Genera un documento iterando sección por sección.
    Retorna el contenido completo como string, o None si falló todo.
    """
    secciones     = decomp.get("sections", [])
    category      = decomp.get("category", categoria_id)
    titulos       = [s["title"] for s in secciones]
    todas_fuentes = formatear_todas_fuentes(top10)
    lang_instr    = LANG_INSTRUCTION_ES if idioma == "es" else LANG_INSTRUCTION_EN

    partes = []

    # ── INTRO ──
    if doc_info.get("instruccion_intro"):
        prompt_intro = doc_info["instruccion_intro"].format(
            lang_instruction   = lang_instr,
            category           = category,
            titulos_secciones  = ", ".join(titulos),
            n_fuentes          = len(top10),
            todas_fuentes      = todas_fuentes,
            contexto_doc       = contexto_doc[:2000]  # intro no necesita todo el contexto
        )
        print(f"      📝 Generando intro...")
        texto = llamar_groq_con_retry(prompt_intro, "intro")
        if texto:
            partes.append(filtrar_urls_validas(texto, urls_validas))
        time.sleep(DELAY_ENTRE_SECCIONES)

    # ── SECCIONES ──
    if doc_info.get("instruccion_seccion"):
        for idx, seccion in enumerate(secciones):
            refs            = seccion.get("source_refs", [])
            fuentes_seccion = formatear_fuentes_seccion(refs, top10)

            prompt_sec = doc_info["instruccion_seccion"].format(
                lang_instruction = lang_instr,
                titulo           = seccion["title"],
                summary          = seccion.get("summary", ""),
                keywords         = ", ".join(seccion.get("keywords", [])),
                fuentes_seccion  = fuentes_seccion,
                todas_fuentes    = todas_fuentes,
                category         = category,
                contexto_doc     = contexto_doc
            )

            print(f"      📝 Sección {idx+1}/{len(secciones)}: {seccion['title'][:55]}...")
            texto = llamar_groq_con_retry(prompt_sec, f"sec_{idx+1}")
            if texto:
                partes.append(filtrar_urls_validas(texto, urls_validas))
            else:
                # Sección fallida: marcador explícito con contexto
                partes.append(
                    f"\n## {seccion['title']}\n\n"
                    f"> ⚠️ Esta sección no pudo generarse (error de API tras {MAX_REINTENTOS} intentos).\n"
                )

            if idx < len(secciones) - 1:
                time.sleep(DELAY_ENTRE_SECCIONES)

    # ── CIERRE ──
    if doc_info.get("instruccion_cierre"):
        prompt_cierre = doc_info["instruccion_cierre"].format(
            lang_instruction  = lang_instr,
            category          = category,
            titulos_secciones = ", ".join(titulos),
            todas_fuentes     = todas_fuentes,
            contexto_doc      = contexto_doc[:2000]
        )
        print(f"      📝 Generando cierre...")
        time.sleep(DELAY_ENTRE_SECCIONES)
        texto = llamar_groq_con_retry(prompt_cierre, "cierre")
        if texto:
            partes.append(filtrar_urls_validas(texto, urls_validas))

    return "\n\n---\n\n".join(partes) if partes else None


def generar_executive_summary(
    categoria_id: str,
    doc_info: dict,
    decomp: dict,
    top10: list,
    urls_validas: set,
    idioma: str,
    contexto_doc: str
) -> str | None:
    """El executive summary se genera de una sola llamada."""
    secciones = decomp.get("sections", [])
    category  = decomp.get("category", categoria_id)
    lang_instr = LANG_INSTRUCTION_ES if idioma == "es" else LANG_INSTRUCTION_EN

    titulos_y_summaries = "\n".join([
        f"- {s['title']}: {s.get('summary', '')}"
        for s in secciones
    ])

    top3 = top10[:3]
    top3_fuentes = "\n".join([
        f"  [{i}] {s.get('url','')} — {s.get('domain','')}"
        for i, s in enumerate(top3)
    ])

    prompt = doc_info["instruccion_cierre"].format(
        lang_instruction    = lang_instr,
        category            = category,
        titulos_y_summaries = titulos_y_summaries,
        top3_fuentes        = top3_fuentes,
        contexto_doc        = contexto_doc[:3000]
    )

    print(f"      📝 Generando executive summary...")
    texto = llamar_groq_con_retry(prompt, "summary")
    if not texto:
        return None
    return filtrar_urls_validas(texto, urls_validas)


# ─── PROCESADOR PRINCIPAL ─────────────────────────────────────────────────────

def procesar_documento(
    categoria_id: str,
    doc_info: dict,
    decomp: dict,
    top10: list,
    urls_validas: set,
    idioma: str,
    contexto_doc: str,
    forzar: bool = False
) -> bool:

    output_dir  = os.path.join(EXPANSION_DIR, categoria_id)
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"{doc_info['id']}.md")

    if os.path.exists(output_path) and not forzar:
        print(f"    ⏭️  Ya existe: {doc_info['id']}.md")
        return True

    print(f"    🔄 [{doc_info['id']}] {doc_info['nombre']}")

    if doc_info["id"] == "10_summary":
        contenido = generar_executive_summary(
            categoria_id, doc_info, decomp, top10, urls_validas, idioma, contexto_doc
        )
    else:
        contenido = generar_documento_por_secciones(
            categoria_id, doc_info, decomp, top10, urls_validas, idioma, contexto_doc
        )

    if not contenido:
        print(f"    ❌ Falló completamente: {doc_info['id']}.md")
        return False

    contenido_final = header_md(categoria_id, doc_info, len(top10)) + contenido

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(contenido_final)

    kb = len(contenido_final) / 1024
    print(f"    ✅ Guardado: {doc_info['id']}.md ({kb:.1f} KB)")
    return True


def procesar_categoria(
    categoria_id: str,
    solo_doc: str = None,
    forzar: bool = False
) -> bool:

    print(f"\n{'='*60}")
    print(f"  Categoría: {categoria_id}")
    print(f"{'='*60}")

    # Cargar decomposition.json
    decomp_path = os.path.join(DECOMPOSITION_DIR, categoria_id, "decomposition.json")
    if not os.path.exists(decomp_path):
        print(f"  ❌ No encontrado: {decomp_path}")
        print(f"     Ejecutá primero: python decomposer.py --categoria {categoria_id}")
        return False

    with open(decomp_path, "r", encoding="utf-8") as f:
        decomp = json.load(f)

    top10 = decomp.get("top_10_sources", [])
    if not top10:
        print(f"  ❌ top_10_sources vacío en decomposition.json")
        return False

    urls_validas = {s.get("url", "").rstrip("/") for s in top10}
    secciones    = decomp.get("sections", [])
    n_secciones  = len(secciones)

    # Detectar idioma
    idioma = detectar_idioma(categoria_id, secciones)
    print(f"  🌐 Idioma detectado: {'Español' if idioma == 'es' else 'English'}")

    # Cargar contexto del DOCUMENTO_FINAL
    contexto_doc = cargar_contexto_doc_final(categoria_id)
    if contexto_doc:
        print(f"  📄 Contexto doc final: {len(contexto_doc)} chars cargados")
    else:
        print(f"  ⚠️  Sin contexto de DOCUMENTO_FINAL (continuando sin él)")

    print(f"  📋 Secciones: {n_secciones}")
    print(f"  🔗 Fuentes:   {len(urls_validas)}")

    # Filtrar documentos a generar
    docs_a_generar = DOCUMENTOS
    if solo_doc:
        docs_a_generar = [d for d in DOCUMENTOS if solo_doc in d["id"]]
        if not docs_a_generar:
            print(f"  ❌ Documento '{solo_doc}' no encontrado.")
            print(f"     Opciones: {[d['id'] for d in DOCUMENTOS]}")
            return False

    exitosos, fallidos = 0, 0

    for i, doc_info in enumerate(docs_a_generar):
        ok = procesar_documento(
            categoria_id, doc_info, decomp, top10,
            urls_validas, idioma, contexto_doc, forzar=forzar
        )
        if ok:
            exitosos += 1
        else:
            fallidos += 1

        if i < len(docs_a_generar) - 1:
            time.sleep(DELAY_ENTRE_DOCS)

    print(f"\n  Resultado: ✅ {exitosos} docs  ❌ {fallidos} docs")
    return fallidos == 0


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="ANA Source Expander v2 — con rate limiting inteligente y foco en RRII"
    )
    parser.add_argument("--categoria", type=str, default=None,
                        help="Procesar solo esta categoría")
    parser.add_argument("--doc", type=str, default=None,
                        help="Generar solo este documento (ej: 09_future)")
    parser.add_argument("--forzar", action="store_true",
                        help="Regenerar aunque el archivo ya exista")
    args = parser.parse_args()

    if GROQ_API_KEY == "TU_API_KEY_AQUI":
        print("❌ Configurá tu GROQ_API_KEY:")
        print("   export GROQ_API_KEY='tu_clave_aqui'")
        print("   o en Windows: set GROQ_API_KEY=tu_clave_aqui")
        return

    # Determinar categorías a procesar
    if args.categoria:
        categorias = [args.categoria]
    else:
        categorias = sorted([
            os.path.basename(os.path.dirname(f))
            for f in glob.glob(os.path.join(DECOMPOSITION_DIR, "*", "decomposition.json"))
        ])
        if not categorias:
            print(f"❌ No hay decomposition.json en: {DECOMPOSITION_DIR}")
            print(f"   Ejecutá primero: python decomposer.py")
            return
        print(f"📋 Categorías encontradas: {len(categorias)}")
        for c in categorias:
            print(f"   - {c}")

    exitosas, fallidas = 0, 0

    for i, categoria in enumerate(categorias):
        ok = procesar_categoria(categoria, solo_doc=args.doc, forzar=args.forzar)
        if ok:
            exitosas += 1
        else:
            fallidas += 1

        if i < len(categorias) - 1:
            print(f"\n  ⏳ Pausa entre categorías ({DELAY_ENTRE_CATEGORIAS}s)...")
            time.sleep(DELAY_ENTRE_CATEGORIAS)

    print(f"\n{'='*60}")
    print(f"  RESUMEN FINAL")
    print(f"  ✅ Categorías OK:       {exitosas}")
    print(f"  ❌ Categorías fallidas: {fallidas}")
    print(f"  📁 Output: 7_SOURCE_EXPANSION/")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
