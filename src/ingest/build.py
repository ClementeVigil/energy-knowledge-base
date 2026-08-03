#!/usr/bin/env python3
"""
ANA (Artificial Networked Analyst) — Setup v3.0
Arquitectura de 5 capas: DISCOVERY → VALIDATION → RANKING → HYDRATION → NOTEBOOK_READY

Genera la estructura completa del proyecto ANA v3 con:
  - Prompts de DISCOVERY (identificación de fuentes)
  - Prompts de HYDRATION (síntesis de documentos analíticos)
  - Carpetas para pipeline de 5 etapas
  - Scripts de automatización

Uso: python build.py
"""

import os
import json
from pathlib import Path

BASE_DIR = Path(".") / "ANA_Research_v3"
IAS = ["Claude", "ChatGPT", "Deepseek", "Grok", "Gemini"]

# ─────────────────────────────────────────────
# DEFINICIÓN DE LAS 12 CATEGORÍAS
# ─────────────────────────────────────────────
CATEGORIES = [
    {
        "id": "01",
        "name": "Tecnologías Energéticas",
        "slug": "01_Tecnologias_Energeticas",
        "focus": [
            "energía solar fotovoltaica y termosolar",
            "energía eólica onshore y offshore",
            "almacenamiento de energía (baterías, hidrógeno, CAES, gravedad)",
            "energía nuclear (fisión convencional y fusión)",
            "geotermia y energía oceánica",
            "redes eléctricas inteligentes (smart grids) y microrredes",
            "captura y almacenamiento de carbono (CCS/CCUS)",
            "combustibles sintéticos y e-fuels",
            "eficiencia energética en edificios e industria",
        ],
        "strategic_angle": "Identificar qué tecnologías alcanzarán madurez comercial antes de 2030 y cuáles siguen en etapa experimental. Detectar cuellos de botella técnicos y brechas de financiamiento.",
        "hydration_focus": "Estado tecnológico global, curvas de aprendizaje, LCOE comparativo, barreras de escala, cadenas de suministro críticas y proyecciones de despliegue 2025-2035.",
    },
    {
        "id": "02",
        "name": "Infraestructura Energética",
        "slug": "02_Infraestructura_Energetica",
        "focus": [
            "redes de transmisión y distribución eléctrica",
            "gasoductos, oleoductos e infraestructura de GNL",
            "terminales de exportación/importación de hidrógeno",
            "infraestructura de carga para vehículos eléctricos",
            "plantas de generación y parques renovables a gran escala",
            "interconexiones eléctricas transfronterizas",
            "resiliencia y ciberseguridad de infraestructura crítica",
        ],
        "strategic_angle": "Mapear las brechas críticas de infraestructura que frenan la transición energética.",
        "hydration_focus": "Inventario de infraestructura crítica global, proyectos emblema, brechas de inversión, vulnerabilidades geopolíticas y proyecciones de expansión por región.",
    },
    {
        "id": "03",
        "name": "Mercados Energéticos",
        "slug": "03_Mercados_Energeticos",
        "focus": [
            "mercados spot y futuros de electricidad (EEX, EPEX, MISO, PJM)",
            "mercados de petróleo y gas (WTI, Brent, TTF, Henry Hub)",
            "mercados de carbono (EU ETS, RGGI, mercados voluntarios)",
            "mercados de certificados de energía renovable (RECs, GOs)",
            "volatilidad energética y gestión de riesgos",
            "mercados emergentes de hidrógeno",
            "power purchase agreements (PPAs) corporativos",
        ],
        "strategic_angle": "Comprender la dinámica de precios, volatilidad y arbitraje en mercados energéticos.",
        "hydration_focus": "Estructura y funcionamiento de mercados clave, drivers de precio, señales de cambio estructural, impacto de renovables en mercados mayoristas y evolución regulatoria.",
    },
    {
        "id": "04",
        "name": "Empresas e Industria Energética",
        "slug": "04_Empresas_e_Industria_Energetica",
        "focus": [
            "majors petroleras y su transformación energética",
            "utilities eléctricas líderes y su mix de generación",
            "empresas de energías renovables puras",
            "startups y scale-ups del sector energético",
            "cadenas de suministro críticas",
            "fusiones, adquisiciones y consolidación del sector",
            "estrategias ESG y compromisos net-zero corporativos",
        ],
        "strategic_angle": "Identificar qué empresas lideran la transición y cuáles están en riesgo de stranded assets.",
        "hydration_focus": "Análisis competitivo del sector, estrategias de transición de majors, líderes renovables puros, M&A recientes, riesgo de activos varados y reconfiguración del poder corporativo.",
    },
    {
        "id": "05",
        "name": "Política y Regulación Energética",
        "slug": "05_Politica_y_Regulacion_Energetica",
        "focus": [
            "Inflation Reduction Act (IRA) y su impacto global",
            "European Green Deal y paquete Fit for 55",
            "políticas de carbono, subsidios y eliminación de combustibles fósiles",
            "marcos regulatorios de mercados eléctricos",
            "acuerdos climáticos internacionales (COP, NDCs, Paris Agreement)",
            "regulación de hidrógeno y nuevos vectores energéticos",
            "políticas de seguridad energética nacional",
        ],
        "strategic_angle": "Mapear el paisaje regulatorio global y detectar divergencias entre jurisdicciones.",
        "hydration_focus": "Comparativa regulatoria global, efectos del IRA y Green Deal, taxonomías verdes, políticas de carbono por jurisdicción e impacto en flujos de inversión.",
    },
    {
        "id": "06",
        "name": "Finanzas e Inversión Energética",
        "slug": "06_Finanzas_e_Inversion_Energetica",
        "focus": [
            "flujos globales de inversión en energías renovables",
            "bonos verdes, bonos de sostenibilidad y deuda climática",
            "fondos de capital riesgo (VC) y private equity en cleantech",
            "financiamiento de proyectos (project finance) en energía",
            "riesgo de stranded assets en combustibles fósiles",
            "criterios ESG en análisis de inversión energética",
            "bancos de desarrollo y financiamiento multilateral",
        ],
        "strategic_angle": "Entender hacia dónde fluye el capital energético global.",
        "hydration_focus": "Flujos de inversión por tecnología y región, instrumentos financieros innovadores, retornos comparativos, brechas en mercados emergentes y evolución del mercado de bonos verdes.",
    },
    {
        "id": "07",
        "name": "Transición Energética",
        "slug": "07_Transicion_Energetica",
        "focus": [
            "escenarios de descarbonización (IEA Net Zero 2050, IPCC 1.5°C)",
            "electrificación de la economía",
            "rol del hidrógeno verde en la transición",
            "just transition: impactos sociales y laborales",
            "transición energética en economías emergentes",
            "eliminación progresiva del carbón y los combustibles fósiles",
            "métricas de descarbonización",
        ],
        "strategic_angle": "Evaluar la velocidad y equidad de la transición energética global.",
        "hydration_focus": "Análisis comparativo de escenarios de descarbonización, velocidad real de la transición vs objetivos, justicia energética, cuellos de botella sistémicos e implicaciones geopolíticas.",
    },
    {
        "id": "08",
        "name": "Datos Energéticos",
        "slug": "08_Datos_Energeticos",
        "focus": [
            "bases de datos de generación eléctrica por país y fuente",
            "estadísticas de consumo de energía primaria y final",
            "datos de emisiones de CO2 del sector energético",
            "datasets de precios de energía históricos y en tiempo real",
            "datos de capacidad instalada renovable y fósil",
            "repositorios de datos abiertos (IEA, BP Statistical Review, IRENA, EIA)",
            "APIs y herramientas de visualización de datos energéticos",
        ],
        "strategic_angle": "Identificar las fuentes de datos más fiables y actualizadas para benchmarking energético.",
        "hydration_focus": "Ecosistema de datos energéticos globales, comparativa de fuentes, metodologías de medición, gaps de datos en mercados emergentes y herramientas de análisis avanzado.",
    },
    {
        "id": "09",
        "name": "Ecosistema de Innovación Energética",
        "slug": "09_Ecosistema_Innovacion_Energetica",
        "focus": [
            "aceleradoras e incubadoras de energía",
            "laboratorios nacionales de I+D energético (NREL, DOE labs, Fraunhofer)",
            "programas de financiamiento a la innovación (ARPA-E, Horizon Europe)",
            "patentes en cleantech: tendencias y líderes",
            "transferencia tecnológica universidad-empresa en energía",
            "ecosistemas de startups energéticas por hub geográfico",
            "tecnologías emergentes en TRL bajo",
        ],
        "strategic_angle": "Mapear el ecosistema de innovación que dará forma a la energía de 2030-2040.",
        "hydration_focus": "Geografía de la innovación energética global, tecnologías en TRL crítico, flujos de VC en cleantech, competencia EE.UU.-China-Europa en patentes y proyecciones de madurez tecnológica.",
    },
    {
        "id": "10",
        "name": "Geopolítica de la Energía",
        "slug": "10_Geopolitica_de_la_Energia",
        "focus": [
            "dependencias energéticas y seguridad de suministro",
            "rol de OPEC+ y poder de los países productores",
            "geopolítica del hidrógeno: nuevas rutas y exportadores",
            "minerales críticos para la transición y su geopolítica",
            "sanciones energéticas y weaponización del gas",
            "competencia EE.UU.-China en tecnología energética",
            "corredores energéticos estratégicos",
        ],
        "strategic_angle": "Comprender cómo la transición energética redistribuye el poder geopolítico global.",
        "hydration_focus": "Mapa de dependencias energéticas globales, nuevas rutas del hidrógeno, control de minerales críticos, competencia tecnológica sino-americana e impacto de sanciones en mercados.",
    },
    {
        "id": "11",
        "name": "Expertos y Redes Energéticas",
        "slug": "11_Expertos_y_Redes_Energeticas",
        "focus": [
            "investigadores académicos líderes en energía por especialidad",
            "analistas de mercado e industria de referencia",
            "think tanks y centros de investigación energética por región",
            "redes profesionales y asociaciones del sector",
            "conferencias internacionales de energía",
            "organismos internacionales de energía (IEA, IRENA, OPEC, WEC)",
        ],
        "strategic_angle": "Identificar las voces más autorizadas y las redes de conocimiento más influyentes.",
        "hydration_focus": "Cartografía del conocimiento energético global, think tanks por orientación geopolítica, academia vs. industria, redes de influencia en política y consensos emergentes en el debate.",
    },
    {
        "id": "12",
        "name": "Consumo y Demanda de Energía",
        "slug": "12_Consumo_y_Demanda_Energia",
        "focus": [
            "patrones de consumo energético por sector",
            "eficiencia energética: métricas, programas y resultados",
            "respuesta de la demanda (demand response) y flexibilidad",
            "electrificación del consumo: vehículos eléctricos, bombas de calor",
            "consumo energético de centros de datos e IA",
            "pobreza energética y acceso a la energía (SDG 7)",
            "proyecciones de demanda energética global",
        ],
        "strategic_angle": "Entender cómo evoluciona la demanda energética bajo presión de eficiencia, electrificación y digitalización.",
        "hydration_focus": "Evolución de la demanda global por sector y región, impacto de IA y digitalización en consumo, electrificación del transporte e industria, pobreza energética y proyecciones a 2050.",
    },
]

# ─────────────────────────────────────────────
# PROMPT DE DISCOVERY v3
# ─────────────────────────────────────────────
def build_discovery_prompt(cat: dict) -> str:
    focus_list = "\n".join(f"  - {f}" for f in cat["focus"])
    return f"""# PROMPT ANA v3.0 — DISCOVERY
# Categoría {cat['id']}: {cat['name'].upper()}
# Capa: 1_DISCOVERY | Sistema ANA (Artificial Networked Analyst)
# Compatibilidad: Claude · ChatGPT · Deepseek · Grok · Gemini
# ══════════════════════════════════════════════════════════════════════════════

## ROL

Eres el módulo de DISCOVERY del sistema ANA. Tu misión es identificar y catalogar
las mejores fuentes de conocimiento sobre la categoría asignada. NO generes análisis
todavía — solo identifica y describe fuentes reales y verificables.

**Ángulo estratégico:**
{cat['strategic_angle']}

---

## CATEGORÍA: {cat['id']} — {cat['name']}

**Focos temáticos:**
{focus_list}

---

## ⚠️ REGLAS OBLIGATORIAS

### REGLA 1 — FORMATO DE RECURSO
Cada recurso debe tener esta estructura exacta:

```
**Título:** [nombre completo]
**URL:** [https://... | NO DISPONIBLE | PAYWALL]
**DOI:** [doi:10.XXXX/XXXX | N/A]
**Tipo:** [paper / informe / dataset / video / organización / experto]
**Institución:** [nombre de la organización emisora]
**Año:** [YYYY]
**Búsqueda sugerida:** `[texto para copiar en Google Scholar / Google]`
**Descripción:** [2-3 líneas de relevancia estratégica]
```

### REGLA 2 — SOLO RECURSOS REALES
No inventes URLs. Si no conocés el link exacto, usá [VERIFICAR] pero siempre
completá la búsqueda sugerida con términos precisos.

### REGLA 3 — PRIORIDAD DE FUENTES
1. Papers con DOI (Nature Energy, Energy Policy, Applied Energy, arXiv)
2. Informes institucionales (IEA, IRENA, BNEF, RMI, Chatham House)
3. Datasets descargables (IEA Data, IRENASTAT, EIA, Our World in Data)
4. Videos de conferencias (CERAWeek, IEA, BNEF Summit, MIT Energy)

---

## SECCIONES DE DISCOVERY

### 📚 SECCIÓN 1 — PAPERS ACADÉMICOS (5-10 papers)
Prioriza: Nature Energy, Energy Policy, Applied Energy, Renewable Energy, arXiv, IEEE.
Incluye: Autores | Revista | Año | DOI

### 🏭 SECCIÓN 2 — INFORMES Y THINK TANKS (5-10 informes)
Prioriza: IEA, IRENA, BNEF, Wood Mackenzie, Lazard, RMI, EMBER, McKinsey GI.
Incluye: Organización | Año | Tipo de informe

### 📊 SECCIÓN 3 — DATASETS (5-8 datasets)
Solo datasets con descarga directa. Incluye: Frecuencia | Variables clave | Formato (CSV/API/Excel)

### 🏛️ SECCIÓN 4 — ORGANIZACIONES CLAVE (8-12 organizaciones)
Con link directo a su repositorio de publicaciones.

### 👤 SECCIÓN 5 — EXPERTOS (5-8 expertos)
Con Google Scholar o perfil institucional. Incluye: Cargo | Especialidad.

### 🎥 SECCIÓN 6 — VIDEOS Y CONFERENCIAS (5-8 videos)
Con link directo a YouTube o plataforma de conferencia.

---

## FORMATO DE SALIDA

Responde en Markdown estructurado. Al final, agrega una sección:

### 🎯 TOP 5 RECURSOS PARA HYDRATION
Lista los 5 recursos de mayor calidad analítica para procesamiento en profundidad.
Justifica brevemente por qué cada uno es prioritario.

---
*ANA v3.0 | Discovery Layer | {cat['id']} {cat['name']}*
"""


# ─────────────────────────────────────────────
# PROMPT DE HYDRATION v3
# ─────────────────────────────────────────────
def build_hydration_prompt(cat: dict) -> str:
    focus_list = "\n".join(f"  - {f}" for f in cat["focus"])
    return f"""# PROMPT ANA v3.0 — HYDRATION
# Categoría {cat['id']}: {cat['name'].upper()}
# Capa: 4_HYDRATION | Sistema ANA (Artificial Networked Analyst)
# Objetivo: Documento analítico de 3000-8000 palabras para NotebookLM
# ══════════════════════════════════════════════════════════════════════════════

## ROL

Eres el módulo de HYDRATION del sistema ANA. Tu misión es producir un DOCUMENTO
ANALÍTICO PROFUNDO sobre la categoría asignada. Este documento será importado
directamente a NotebookLM como fuente de conocimiento primaria.

**NO es una lista de recursos. Es un análisis narrativo estructurado.**

---

## CATEGORÍA: {cat['id']} — {cat['name']}

**Ángulo estratégico:**
{cat['strategic_angle']}

**Foco de hidratación:**
{cat['hydration_focus']}

**Temas a cubrir:**
{focus_list}

---

## ⚠️ ESPECIFICACIONES DEL DOCUMENTO

### Extensión
- Mínimo: 3000 palabras
- Óptimo: 5000-6000 palabras
- Máximo: 8000 palabras

### Estilo
- Narrativo y analítico (NO listas de bullets)
- Tono académico-estratégico
- Densidad informativa alta
- Citas de papers y fuentes específicas integradas en el texto

### Calidad de fuentes
- Citar papers reales con autores y año cuando sea posible
- Mencionar datos numéricos concretos (cifras, porcentajes, años)
- Referenciar instituciones específicas (IEA, IRENA, BNEF, etc.)
- NO inventar datos o citas

---

## ESTRUCTURA OBLIGATORIA DEL DOCUMENTO

### 1. INTRODUCCIÓN (200-400 palabras)
- Contextualizar el tema dentro del sistema energético global
- Establecer la relevancia estratégica para Relaciones Internacionales
- Plantear las preguntas analíticas centrales del documento

### 2. PANORAMA GLOBAL (400-700 palabras)
- Estado actual del campo a nivel mundial
- Tendencias dominantes con datos cuantitativos
- Comparativa regional (EE.UU., Europa, Asia, Economías Emergentes)
- Evolución histórica reciente (últimos 5-10 años)

### 3. ANÁLISIS TECNOLÓGICO Y/O ECONÓMICO (600-1000 palabras)
- Fundamentos técnicos o económicos del tema
- Métricas clave del sector (LCOE, costos, eficiencias, escalas)
- Barreras y catalizadores de desarrollo
- Comparativa de tecnologías o instrumentos alternativos

### 4. PAPERS Y EVIDENCIA ACADÉMICA (400-700 palabras)
- Síntesis de los hallazgos académicos más relevantes
- Debates activos en la literatura científica
- Consensos emergentes y controversias
- Referencias a estudios específicos con autores y fechas

### 5. DATASETS Y EVIDENCIA EMPÍRICA (300-500 palabras)
- Qué dicen los datos sobre el estado actual
- Fuentes estadísticas primarias (IEA, IRENA, EIA, BP)
- Series temporales relevantes y lo que revelan
- Gaps de información identificados

### 6. ACTORES INDUSTRIALES Y EMPRESARIALES (400-700 palabras)
- Empresas líderes y sus estrategias
- Cadenas de valor y concentración de mercado
- Startups e innovadores disruptivos
- Geografía del poder corporativo en el sector

### 7. IMPLICACIONES GEOPOLÍTICAS (400-700 palabras)
- Cómo este tema redistribuye poder entre países
- Nuevas dependencias y vulnerabilidades
- Ganadores y perdedores de las tendencias actuales
- Vectores de conflicto y cooperación internacional

### 8. CONCLUSIONES ESTRATÉGICAS (300-500 palabras)
- Síntesis de los hallazgos más importantes
- Preguntas abiertas que merecen seguimiento
- Implicaciones para política exterior y análisis de RRII
- Horizonte temporal: qué esperar en 2025-2030

---

## REFERENCIAS

Al final del documento incluye una sección de referencias con:
- Al menos 10 fuentes citadas
- Formato: Autor(es) (Año). Título. Fuente/Revista. URL o DOI si aplica.

---

## INSTRUCCIÓN FINAL

Produce el documento completo sin interrupciones. No incluyas meta-comentarios
("aquí está el documento", "espero que sea útil", etc.).
Comienza directamente con el título del documento y el cuerpo del texto.

**Título del documento:** "Análisis Estratégico: {cat['name']} en el Sistema Energético Global"

---
*ANA v3.0 | Hydration Layer | {cat['id']} {cat['name']}*
"""


# ─────────────────────────────────────────────
# README GLOBAL v3
# ─────────────────────────────────────────────
def build_global_readme() -> str:
    return """# 🔬 ANA Research System v3.0 — Knowledge Synthesis Architecture

Sistema ANA v3: de la **lista de recursos** al **documento analítico**.
Pipeline de 5 capas diseñado para producir conocimiento profundo para NotebookLM.

---

## 🆕 Novedades v3.0 vs v2.0

| Capacidad              | v2.0          | v3.0                          |
|------------------------|---------------|-------------------------------|
| Output principal       | Listas de recursos | Documentos analíticos 3k-8k palabras |
| Prompts               | 1 por categoría | 2 por categoría (Discovery + Hydration) |
| Validación            | URLs solamente | URLs + DOIs + scoring de calidad |
| Ranking               | Manual        | Automatizado (ranker.py)  |
| Output NotebookLM     | Links a subir | Documentos .md listos para cargar |
| Pipeline              | 2 etapas      | 5 capas completas             |

---

## 📁 Arquitectura de Carpetas

```
ANA_Research_v3/
├── README.md
├── ANA_index.json
│
├── 1_DISCOVERY/               ← Resultados de prompts de discovery
│   └── [12 categorías]/
│       ├── Claude/
│       ├── ChatGPT/
│       ├── Deepseek/
│       ├── Grok/
│       └── Gemini/
│
├── 2_VALIDATION/              ← Reportes del validador
│   ├── reports/
│   └── ANA_validation_index.json
│
├── 3_RANKING/                 ← Recursos rankeados por calidad
│   └── [categoría]_ranked.json
│
├── 4_HYDRATION/               ← Documentos analíticos en proceso
│   └── [categoría]_hydration/
│       ├── [IA]/resultado.md
│       └── DOCUMENTO_FINAL.md
│
├── 5_NOTEBOOK_READY/          ← Documentos finales para NotebookLM
│   └── [categoría]_analysis.md
│
└── PROMPTS/
    ├── [XX]_DISCOVERY_PROMPT.md
    └── [XX]_HYDRATION_PROMPT.md
```

---

## 🔄 Flujo de Trabajo v3.0

```
PASO 1 — DISCOVERY
  Copiar DISCOVERY_PROMPT en cada IA
  Guardar respuestas en 1_DISCOVERY/[categoría]/[IA]/resultado.md

PASO 2 — VALIDATION
  python validator.py
  Revisa reportes en 2_VALIDATION/reports/

PASO 3 — RANKING
  python ranker.py
  Revisa scores en 3_RANKING/

PASO 4 — HYDRATION
  Copiar HYDRATION_PROMPT en cada IA (incluir top recursos del ranking)
  Guardar documentos en 4_HYDRATION/

PASO 5 — NOTEBOOK READY
  python notebook_export.py
  Documentos finales en 5_NOTEBOOK_READY/ → cargar en NotebookLM
```

---

## 🛠️ Scripts del Sistema

| Script                  | Función                                     |
|-------------------------|---------------------------------------------|
| `build.py`       | Genera toda la estructura del proyecto      |
| `validator.py`   | Valida URLs, DOIs y genera reportes         |
| `ranker.py`         | Evalúa y rankea recursos por calidad        |
| `hydrator.py`       | Gestiona el proceso de hidratación          |
| `notebook_export.py`| Exporta documentos finales para NotebookLM  |

---

## 📏 Objetivos de Calidad por Documento

- Extensión: 3000–8000 palabras
- Estructura: 8 secciones narrativas
- Fuentes: mínimo 10 referencias verificables
- Datos: cifras concretas y series temporales
- Citas: papers con autores, años y DOIs cuando disponibles

---
*ANA Research System v3.0 | 12 categorías | 5 capas | 5 IAs*
"""


# ─────────────────────────────────────────────
# FUNCIÓN PRINCIPAL
# ─────────────────────────────────────────────
def create_ana_v3():
    print("=" * 65)
    print("  ANA Research System v3.0 — Knowledge Synthesis Architecture")
    print("=" * 65)

    BASE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"\n✅ Directorio base: {BASE_DIR.resolve()}")

    # README global
    (BASE_DIR / "README.md").write_text(build_global_readme(), encoding="utf-8")

    # Índice JSON
    index = {
        "project": "ANA Research System",
        "version": "3.0",
        "architecture": "5-layer pipeline: DISCOVERY → VALIDATION → RANKING → HYDRATION → NOTEBOOK_READY",
        "features": [
            "discovery_prompts",
            "hydration_prompts",
            "url_validation",
            "doi_validation",
            "quality_ranking",
            "analytical_documents",
            "notebooklm_export"
        ],
        "ias": IAS,
        "categories": [{"id": c["id"], "name": c["name"], "slug": c["slug"]} for c in CATEGORIES],
        "target_document_length": "3000-8000 words",
        "pipeline_layers": [
            "1_DISCOVERY",
            "2_VALIDATION",
            "3_RANKING",
            "4_HYDRATION",
            "5_NOTEBOOK_READY"
        ]
    }
    (BASE_DIR / "ANA_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Crear capas del pipeline
    pipeline_layers = [
        "1_DISCOVERY",
        "2_VALIDATION",
        "3_RANKING",
        "4_HYDRATION",
        "5_NOTEBOOK_READY",
        "PROMPTS",
    ]

    for layer in pipeline_layers:
        (BASE_DIR / layer).mkdir(exist_ok=True)

    (BASE_DIR / "2_VALIDATION" / "reports").mkdir(exist_ok=True)

    print(f"\n✅ Pipeline de 5 capas creado")

    # Generar prompts y estructura por categoría
    print(f"\n{'─' * 65}")
    print("  Generando 12 categorías con prompts DISCOVERY + HYDRATION...")
    print(f"{'─' * 65}")

    for cat in CATEGORIES:
        # Carpeta de discovery con subcarpetas por IA
        discovery_cat = BASE_DIR / "1_DISCOVERY" / cat["slug"]
        discovery_cat.mkdir(parents=True, exist_ok=True)

        for ia in IAS:
            ia_dir = discovery_cat / ia
            ia_dir.mkdir(exist_ok=True)
            placeholder = f"""# {ia} — DISCOVERY | {cat['id']} {cat['name']}

## Estado: ⏳ Pendiente

1. Abre `../../PROMPTS/{cat['id']}_DISCOVERY_PROMPT.md`
2. Copia el contenido completo en {ia}
3. Guarda la respuesta aquí como `resultado.md`

> Luego corre: python validator.py
"""
            (ia_dir / "INSTRUCCIONES.md").write_text(placeholder, encoding="utf-8")

        # Carpeta de hydration con subcarpetas por IA
        hydration_cat = BASE_DIR / "4_HYDRATION" / f"{cat['slug']}_hydration"
        hydration_cat.mkdir(parents=True, exist_ok=True)

        for ia in IAS:
            ia_dir = hydration_cat / ia
            ia_dir.mkdir(exist_ok=True)
            placeholder = f"""# {ia} — HYDRATION | {cat['id']} {cat['name']}

## Estado: ⏳ Pendiente

**Prerequisito:** Completar DISCOVERY y RANKING primero.

1. Abre `../../PROMPTS/{cat['id']}_HYDRATION_PROMPT.md`
2. Agrega al final del prompt los TOP 5 recursos del ranking
3. Copia el prompt completo en {ia}
4. Guarda el documento analítico aquí como `documento.md`

> El documento debe tener 3000-8000 palabras con estructura narrativa.
> Luego corre: python notebook_export.py
"""
            (ia_dir / "INSTRUCCIONES.md").write_text(placeholder, encoding="utf-8")

        # Guardar prompts
        prompts_dir = BASE_DIR / "PROMPTS"

        discovery_path = prompts_dir / f"{cat['id']}_DISCOVERY_PROMPT.md"
        discovery_path.write_text(build_discovery_prompt(cat), encoding="utf-8")

        hydration_path = prompts_dir / f"{cat['id']}_HYDRATION_PROMPT.md"
        hydration_path.write_text(build_hydration_prompt(cat), encoding="utf-8")

        print(f"  ✅ [{cat['id']}] {cat['name']:<35} → DISCOVERY + HYDRATION prompts generados")

    print(f"\n{'=' * 65}")
    print("  ✅ ANA v3.0 GENERADO EXITOSAMENTE")
    print(f"{'=' * 65}")
    print(f"  📁 Directorio   : {BASE_DIR.resolve()}")
    print(f"  🗂️  Categorías   : {len(CATEGORIES)}")
    print(f"  🤖 IAs          : {len(IAS)}")
    print(f"  📝 Prompts      : {len(CATEGORIES) * 2} (Discovery + Hydration)")
    print(f"\n  🚀 FLUJO RÁPIDO:")
    print(f"     1. PROMPTS/{'{XX}'}_DISCOVERY_PROMPT.md → ejecutar en IAs")
    print(f"     2. Guardar en 1_DISCOVERY/[cat]/[IA]/resultado.md")
    print(f"     3. python validator.py")
    print(f"     4. python ranker.py")
    print(f"     5. PROMPTS/{'{XX}'}_HYDRATION_PROMPT.md → ejecutar en IAs")
    print(f"     6. python notebook_export.py")
    print(f"{'=' * 65}\n")


if __name__ == "__main__":
    create_ana_v3()
