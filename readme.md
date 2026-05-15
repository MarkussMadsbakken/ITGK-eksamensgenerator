# ITGK Eksamensgenerator

KI-drevet CLI for å generere og analysere Python-eksamener for TDT4109 (Informasjonsteknologi, grunnkurs) ved NTNU, utviklet som bacheloroppgave av Markus Stuevold Madsbakken, Sofia Håbrekke og Josefine Arntsen.

## Forutsetninger

- Node.js 20+
- Python 3 (i PATH, for statisk analyse)
- Docker (for Qdrant)
- Tilgang til Idun-llm API (`https://llm.hpc.ntnu.no/`)

## Oppsett

**1. Installer avhengigheter**

```bash
npm install --legacy-peer-deps
```

**2. Konfigurer miljøvariabler**

Kopier `.env.example` til `.env` of fyll inn:

```bash
cp .env.example .env
```

```env
IDUN_API_KEY=      # Din IDUN API-nøkkel
IDUN_BASE_URL=     # f.eks. https://llm.hpc.ntnu.no/
```

**3. Start Qdrant**

```bash
docker compose up -d
```

## Bruk

### Generer eksamener

```
npm run dev generate <chain> <knowledge-base> <model> [numExams] [filename]
```

| Argument         | Alternativer                                       | Beskrivelse                    |
| ---------------- | -------------------------------------------------- | ------------------------------ |
| `chain`          | `naive`, `single-agent`, `multi-agent`             | Genereringsstrategi            |
| `knowledge-base` | `all-knowledge`, `exams-knowledge`, `no-knowledge` | Hvilken kontekst som hentes    |
| `model`          | `kimi`, `mistral`, `openai`                        | LLM som brukes                 |
| `numExams`       | heltall                                            | Antall eksamener som genereres |
| `filename`       | string                                             | Prefiks for utdatafilnavn      |

**Eksempler**

```bash
# Generer 3 eksamener med multi-agent-kjeden og alt fagmateriell
npm run dev generate multi-agent all-knowledge kimi 3 exam

# Rask enkelteksamen uten henting av kontekst
npm run dev generate naive no-knowledge openai
```

Utdata skrives til `generations/<chain>/<knowledge-base>/<model>/`:

- `<filename>_<n>.md` — eksamen med oppgaver og løsningsforslag
- `<filename>_<n>_generation_info.json` — tokenbruk, kritikk-runder, hentelogger

### Analyser eksamener

```
npm run dev analyze <type>
```

| Type                   | Beskrivelse                                             |
| ---------------------- | ------------------------------------------------------- |
| `static`               | AST-validitet, forbudte konstruksjoner, parameterantall |
| `theme`                | Temaanalyse                                             |
| `difficulty`           | Vanskelighetsrangering og progresjonvalidering          |
| `solution-validity`    | Kjører løsningsforslag og sjekker for feil              |
| `function-progression` | Funksjonsprogresjon                                     |
| `generation-info`      | Tokenbruk, genereringstid, kritikkløkkestatistikk       |

CLIen vil be deg velge hvilke chain/knowledge-base/model-kombinasjoner som skal analyseres. Resultater lagres i `analysis-results/`.

## Arkitektur

```
src/
├── index.ts                        # CLI-inngangspunkt (Commander)
├── types.ts                        # Delte TypeScript-typer
├── cli/
│   ├── generate.ts                 # Genereringsorkestrator + TUI
│   └── analyze.ts                  # Analyseorkestrator
├── completions/
│   ├── naiveGenerationChain.ts     # Enkel kjede med strukturert utdata
│   ├── singleAgentExamGeneration.ts# Enkelt LLM-agent med verktøybruk
│   ├── examGenerationChain.ts      # Multi-agent-kjede med kritikk-løkke
│   ├── idunClient.ts               # LLM-klientfabrikk
│   ├── embeddingClient.ts          # Qwen3-embeddingklient
│   └── qdrantClient.ts             # Qdrant-klient
├── services/
│   ├── courseKnowledgeService.ts   # Høynivå RAG-søke-API
│   ├── courseKnowledgeRepositoryService.ts # Qdrant-operasjoner
│   └── embeddingService.ts         # Tekst/PDF → embeddings
└── analysis/                       # Ett modul per analysetype (TS + Python)
```

## Modeller

- **`kimi`** - Kimi K2.6
- **`mistral`** - Mistral-Large-3-675B-Instruct-2512-NVFP4
- **`openai`** - gpt-oss-120b

Flere modeller kan legges til ved å legge dem til som gyldige paramtere i CLIen.

## Kjedestrategier

- **`naive`** — Enkelt LLM-kall med strukturert utdata. Raskt, ingen henting.
- **`single-agent`** — LLM-agent som kan kalle et `search_exam_sources`-verktøy for å hente kontekst fra Qdrant før generering.
- **`multi-agent`** — Full agentisk pipeline: scenario-agent finner et scenario, generator-agent lager et utkast, kritiker-agent vurderer det. Løkken gjentas til kvalitetskrav er oppfylt, eller etter 5 iterasjoner. Grundig, men treig.
