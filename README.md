# 🔬 ANA Research System v3.0

> **ANA** (Artificial Networked Analyst) es un sistema de investigación energética multi-IA que produce documentos analíticos profundos orientados a Relaciones Internacionales.
> El pipeline completo va desde la identificación de fuentes hasta la generación de una biblioteca de conocimiento lista para cargar en NotebookLM.

---

## ¿Qué es este sistema?

ANA orquesta 5 IAs (Claude, ChatGPT, Deepseek, Grok, Gemini) sobre 12 categorías del sector energético global. El resultado es una base de conocimiento estructurada en múltiples formatos, diseñada para ser consumida por NotebookLM como fuente de análisis estratégico en política exterior y relaciones internacionales.

El sistema evolucionó durante su ejecución: el plan original contemplaba 5 capas, pero creció hasta 7 capas más una capa de control de calidad. Este README documenta el sistema **tal como quedó**.

---

## Las 12 categorías temáticas

| # | Categoría | Ángulo estratégico |
|---|-----------|-------------------|
| 01 | Tecnologías Energéticas | Madurez comercial y cuellos de botella hacia 2030 |
| 02 | Infraestructura Energética | Brechas críticas que frenan la transición |
| 03 | Mercados Energéticos | Dinámica de precios, volatilidad y arbitraje |
| 04 | Empresas e Industria | Líderes de la transición y riesgo de stranded assets |
| 05 | Política y Regulación | Paisaje regulatorio global y divergencias jurisdiccionales |
| 06 | Finanzas e Inversión | Flujos de capital energético global |
| 07 | Transición Energética | Velocidad y equidad de la descarbonización |
| 08 | Datos Energéticos | Fuentes de datos fiables para benchmarking |
| 09 | Ecosistema de Innovación | Innovaciones que darán forma a la energía 2030–2040 |
| 10 | Geopolítica de la Energía | Redistribución del poder geopolítico por la transición |
| 11 | Expertos y Redes | Voces más autorizadas e influyentes del sector |
| 12 | Consumo y Demanda | Evolución de la demanda bajo electrificación y digitalización |

---

## Estructura del repositorio

```
energy-knowledge-base/
├── LICENSE
├── README.md
├── data/
│   └── raw/
│       ├── 1_DISCOVERY/
│       ├── 2_VALIDATION/
│       ├── 3_RANKING/
│       ├── 4_HYDRATION/
│       ├── 5_NOTEBOOK_READY/
│       ├── 6_DECOMPOSITION/
│       └── 7_SOURCE_EXPANSION/
└── src/
    └── ingest/
        ├── build.py
        ├── cleanup.py
        ├── decomposer.py
        ├── diagnostico.py
        ├── hydrator.py
        ├── notebook_export.py
        ├── prepare_hydration.py
        ├── ranker.py
        ├── renamer.py
        ├── source_expander.py
        └── validator.py
```

Todos los scripts del pipeline viven en `src/ingest/`. Los datos generados (crudos y procesados) viven en `data/raw/`, organizados por capa.

---

## Pipeline completo

```
1_DISCOVERY → 2_VALIDATION → 3_RANKING → (prepare) → 4_HYDRATION → 5_NOTEBOOK_READY → 6_DECOMPOSITION → 7_SOURCE_EXPANSION → (diagnóstico)
```

### Capa 1 — DISCOVERY
Cada IA identifica las mejores fuentes por categoría: papers académicos, informes institucionales (IEA, IRENA, BNEF), datasets, organizaciones, expertos y videos. Los resultados se guardan como `resultado.md` en la carpeta de cada IA.

**Script:** ninguno (proceso manual — prompt copiado en cada IA)
**Input:** `PROMPTS/[XX]_DISCOVERY_PROMPT.md`
**Output:** `data/raw/1_DISCOVERY/[categoría]/[IA]/resultado.md`

---

### Capa 2 — VALIDATION
Valida automáticamente las URLs y DOIs encontrados en la fase de discovery. Genera un reporte de calidad por categoría y un índice JSON con los recursos validados.

**Script:** `src/ingest/validator.py`
**Output:** `data/raw/2_VALIDATION/reports/` + `recursos_validados.json`

---

### Capa 3 — RANKING
Evalúa y rankea los recursos validados por criterios de calidad (score, corroboración entre IAs). Genera rankings por categoría en JSON y Markdown, más un ranking global.

**Script:** `src/ingest/ranker.py`
**Output:** `data/raw/3_RANKING/[categoría]_ranked.json` + `[categoría]_ranking.md` + `RANKING_GLOBAL.md`

---

### Paso intermedio — PREPARE HYDRATION
Combina el prompt de hydration con el bloque TOP 5 del ranking y genera un archivo listo para pegar directamente en cualquier IA. Automatiza lo que en el plan original se hacía a mano.

**Script:** `src/ingest/prepare_hydration.py`
**Input:** `PROMPTS/[XX]_HYDRATION_PROMPT.md` + `data/raw/3_RANKING/[categoría]_ranking.md`
**Output:** `PROMPTS/PROMPTS_[XX]_HYDRATION_PROMPT_READY.md`

---

### Capa 4 — HYDRATION
Cada IA produce un documento analítico narrativo de 3.000–8.000 palabras con estructura de 8 secciones. Los documentos de las 5 IAs se consolidan en un `DOCUMENTO_FINAL.md` por categoría.

**Script:** `src/ingest/hydrator.py`
**Input:** `PROMPTS/PROMPTS_[XX]_HYDRATION_PROMPT_READY.md`
**Output:** `data/raw/4_HYDRATION/[categoría]_hydration/[IA]/documento.md` + `DOCUMENTO_FINAL.md`

---

### Capa 5 — NOTEBOOK READY
Exporta los documentos finales en formato optimizado para NotebookLM, incluyendo un índice global y un ZIP con todos los archivos listos para cargar.

**Script:** `src/ingest/notebook_export.py`
**Output:** `data/raw/5_NOTEBOOK_READY/[categoría]_analysis.md` + `INDEX.md` + `ANA_NotebookLM_Pack.zip`

---

### Capa 6 — DECOMPOSITION
Toma cada `DOCUMENTO_FINAL.md` junto con su `ranked.json` y los envía a la API de Groq (Llama 3.3 70B) para estructurar el documento en 6–10 secciones semánticas. El JSON resultante embebe también las `top_10_sources` para alimentar la capa siguiente. Opera con caps progresivos del documento para evitar errores de contexto.

**Script:** `src/ingest/decomposer.py`
**API:** Groq — `llama-3.3-70b-versatile` (requiere `GROQ_API_KEY`)
**Input:** `data/raw/4_HYDRATION/.../DOCUMENTO_FINAL.md` + `data/raw/3_RANKING/[categoría]_ranked.json`
**Output:** `data/raw/6_DECOMPOSITION/[categoría]/decomposition.json`

---

### Capa 7 — SOURCE EXPANSION
La capa de mayor volumen del sistema. Lee cada `decomposition.json` y genera 10 documentos por categoría (120 en total), procesando el documento sección por sección para evitar truncado. Incluye rate limiting inteligente que lee el tiempo de espera del propio error de Groq. Detecta automáticamente el idioma de la categoría y aplica instrucciones en español o inglés. Marca con `[URL_NO_VALIDADA]` cualquier URL que el modelo intente introducir fuera del conjunto validado.

**Script:** `src/ingest/source_expander.py`
**API:** Groq — `llama-3.3-70b-versatile` (requiere `GROQ_API_KEY`)
**Input:** `data/raw/6_DECOMPOSITION/[categoría]/decomposition.json` + `data/raw/4_HYDRATION/.../DOCUMENTO_FINAL.md`
**Output:** `data/raw/7_SOURCE_EXPANSION/[categoría]/` — 10 documentos por categoría:

| Archivo | Contenido |
|---------|-----------|
| `01_academic.md` | Paper académico con abstract, secciones formales, conclusiones y referencias |
| `02_dataset.md` | Tablas de métricas, cifras y estadísticas extraídas por sección |
| `03_insights.md` | 5–7 bullets por sección con datos concretos e implicaciones de RRII |
| `04_qa.md` | 5 pares pregunta-respuesta por sección (mix factual, analítico, geopolítico) |
| `05_explainer.md` | Explicación accesible para estudiante de RRII, con analogías y ejemplos |
| `06_policy.md` | Análisis de política: instrumentos, desafíos y recomendaciones accionables |
| `07_industry.md` | Análisis de mercado: actores, tendencias, oportunidades y riesgos competitivos |
| `08_risks.md` | Tabla de riesgos (técnico, financiero, geopolítico, ambiental) con rating |
| `09_future.md` | Proyecciones a corto, mediano y largo plazo con implicaciones para RRII |
| `10_summary.md` | Executive summary para analista senior: hallazgos clave e implicaciones estratégicas |

---

### Control de calidad — DIAGNÓSTICO
Script sin API que recorre `data/raw/7_SOURCE_EXPANSION/` y detecta documentos truncados, demasiado cortos, con errores de generación, o con DOIs sospechosos en los `decomposition.json`. Genera un reporte Markdown con la lista exacta de comandos para regenerar solo los documentos problemáticos.

**Script:** `src/ingest/diagnostico.py`
**Output:** `ANA_diagnostico_reporte.md`

---

## Scripts del sistema

Todos los scripts residen en `src/ingest/`.

| Script | Capa | Función | API externa |
|--------|------|---------|-------------|
| `build.py` | — | Genera la estructura inicial del proyecto | No |
| `validator.py` | 2 | Valida URLs y DOIs | No |
| `ranker.py` | 3 | Rankea recursos por calidad | No |
| `prepare_hydration.py` | 3→4 | Combina prompt + TOP 5 del ranking | No |
| `hydrator.py` | 4 | Gestiona el proceso de hydration | No |
| `notebook_export.py` | 5 | Exporta documentos finales para NotebookLM | No |
| `decomposer.py` | 6 | Estructura documentos en secciones semánticas | Groq |
| `source_expander.py` | 7 | Genera los 10 documentos por categoría | Groq |
| `renamer.py` | — | Aplica convención de nombres únicos por ruta | No |
| `diagnostico.py` | QA | Detecta problemas en `7_SOURCE_EXPANSION/` | No |
| `cleanup.py` | — | Automatiza el renombrado de todos los scripts (elimina el prefijo `ANA_`, aplica la nomenclatura actual); incluye modo dry-run | No |

---

## Flujo de trabajo

```bash
# PASO 1 — DISCOVERY (manual)
# Ejecutar PROMPTS/[XX]_DISCOVERY_PROMPT.md en cada IA
# Guardar respuestas en data/raw/1_DISCOVERY/[categoría]/[IA]/resultado.md

# PASO 2 — VALIDACIÓN
python src/ingest/validator.py

# PASO 3 — RANKING
python src/ingest/ranker.py

# PASO 3.5 — PREPARAR HYDRATION
python src/ingest/prepare_hydration.py

# PASO 4 — HYDRATION (manual)
# Ejecutar PROMPTS/PROMPTS_[XX]_HYDRATION_PROMPT_READY.md en cada IA
# Guardar en data/raw/4_HYDRATION/[categoría]/[IA]/documento.md
python src/ingest/hydrator.py

# PASO 5 — EXPORTAR A NOTEBOOKLM
python src/ingest/notebook_export.py

# PASO 6 — DECOMPOSITION
export GROQ_API_KEY='tu_clave_aqui'
python src/ingest/decomposer.py

# PASO 7 — SOURCE EXPANSION
python src/ingest/source_expander.py

# QA — DIAGNÓSTICO
python src/ingest/diagnostico.py
# Revisar ANA_diagnostico_reporte.md
# Regenerar documentos problemáticos con --forzar si es necesario:
# python src/ingest/source_expander.py --categoria 01_Tecnologias_Energeticas --doc 09_future --forzar

# MANTENIMIENTO — LIMPIEZA DE NOMENCLATURA
# Renombra scripts a la convención actual (sin prefijo ANA_)
python src/ingest/cleanup.py --dry-run   # previsualizar cambios
python src/ingest/cleanup.py             # aplicar
```

---

## Resultado final

Al completar el pipeline, el sistema produce:

- **60 documentos de hydration** (12 categorías × 5 IAs), de 3.000–8.000 palabras cada uno
- **12 documentos finales consolidados** (`DOCUMENTO_FINAL.md`) listos para NotebookLM
- **12 decompositions** estructuradas en JSON con secciones semánticas y fuentes embebidas
- **120 documentos de expansión** (12 categorías × 10 formatos), orientados a distintos usos analíticos
- **Rankings, reportes de validación y diagnóstico** como metadatos del proceso

**Total:** ~500 archivos en 182 directorios.

---

## Requisitos

- Python 3.10+
- Sin dependencias externas para la mayoría de los scripts (solo librería estándar)
- **Groq API Key** para `src/ingest/decomposer.py` y `src/ingest/source_expander.py`:
  ```bash
  export GROQ_API_KEY='tu_clave_aqui'
  ```
- Acceso manual a las IAs (Claude, ChatGPT, Deepseek, Grok, Gemini) para los pasos de discovery y hydration

---

*ANA Research System v3.0 | 12 categorías | 7 capas | 5 IAs | ~500 archivos*
