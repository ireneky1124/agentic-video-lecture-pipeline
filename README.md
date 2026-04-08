# Homework 7: Agentic Video Lecture Pipeline

This repository implements a **local multi-stage pipeline** that converts a PDF slide deck into a **single narrated MP4**:

1. **Rasterize** the PDF to one PNG per slide.
2. **Agents** (LLM with vision + structured JSON): slide descriptions (chained), premise, arc, and per-slide narration (chained).
3. **TTS** to synthesize one MP3 per slide (with chunk merging when needed).
4. **ffmpeg** builds one video segment per slide (still image + audio, duration follows audio via `-shortest`) and concatenates segments into a final file named after the PDF (e.g. `Lecture_17_AI_screenplays.mp4`).

Generated **PNGs, MP3s, MP4s, and intermediate segments** are **not** meant to be committed; see `.gitignore`. **JSON artifacts** under each `projects/project_*/` folder (for example from a local run) **may** be committed as evidence of agent outputs; media directories remain ignored.

## Assignment checklist (all stages in code)

The end-to-end flow is orchestrated by `run_lecture_pipeline.py` and the `lecture_agents/` package:

| Stage | Output / behavior |
|-------|-------------------|
| 1. Style profile | `--transcript_path` → `lecture_agents/style_agent.py` → repo root **`style.json`** (or use the committed seed file). |
| 2. Project folder | `lecture_agents/project_manager.py` → **`projects/project_YYYYMMDD_HHMMSS/`** with `slide_images/` and `audio/`. |
| 3. Slide descriptions | Vision LLM + prior-description chaining → **`slide_description.json`**. |
| 4. Premise | Reads full slide descriptions → **`premise.json`**. |
| 5. Arc | Reads premise + descriptions → **`arc.json`**. |
| 6. Narration | Vision LLM + style, premise, arc, descriptions, prior narrations → **`slide_description_narration.json`**. |
| 7. Audio | Modular TTS → **`audio/slide_001.mp3`**, … (chunk merge when needed). |
| 8. Video | ffmpeg still + audio per slide, concat → **`<pdf_stem>.mp4`** (see `lecture_agents/video_tools.py`). |

## Repository layout

```
your-repo/
├── README.md
├── requirements.txt
├── .gitignore
├── style.json                 # Speaking style profile (from transcript or seed)
├── run_lecture_pipeline.py    # CLI entrypoint
├── lecture_agents/            # Agents + tools
└── projects/
    └── project_YYYYMMDD_HHMMSS/
        ├── premise.json
        ├── arc.json
        ├── slide_description.json
        ├── slide_description_narration.json
        ├── slide_images/
        ├── audio/
        └── Lecture_<...>.mp4  # final video (generated; gitignored)
```

Place **`Lecture_17_AI_screenplays.pdf`** either:

- in the **repository root**, or
- inside a folder named **`GenAI - hw7 - Agentic Video Lecture Pipeline`** on an ancestor path (the pipeline searches upward),

or pass an explicit path with **`--pdf_path`** (this **wins** over defaults).

## Prerequisites

- **Python 3.10+** (on **3.13+**, `requirements.txt` includes **`audioop-lts`** so **pydub** works after the stdlib `audioop` removal).
- **ffmpeg** for encoding: a **system** `ffmpeg` on `PATH` is ideal. The repo also depends on **`imageio-ffmpeg`**, which supplies a **bundled** ffmpeg binary used when no system ffmpeg is found (video assembly and some pydub paths).
- API keys (depending on providers), typically in a **`.env`** file in the repo root (copy from **`.env.example`**):
  - `OPENAI_API_KEY` — if using `--llm_provider openai` and/or `--tts_provider openai`
  - `ANTHROPIC_API_KEY` — if using `--llm_provider anthropic`

## Setup

```bash
cd "/path/to/GenAI - hw7 - Agentic Video Lecture Pipeline"
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Optional `.env`:

```
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
```

## Style profile (`style.json`)

The **style agent** reads an instructor **transcript or caption file** and writes **`style.json`** at the repo root. It captures fields such as tone, pacing, filler usage, transitions, rhetorical habits, sentence style, audience framing, and related notes. The **narration agent** consumes this file.

- The repo includes a **seed** `style.json` so you can run the full pipeline **without** a transcript (for smoke tests).
- To **regenerate** from your transcript, pass **`--transcript_path`** (see below).

## Running the pipeline

```bash
source .venv/bin/activate
python run_lecture_pipeline.py \
  --pdf_path "/optional/absolute/path/Lecture_17_AI_screenplays.pdf" \
  --transcript_path "/optional/path/instructor_transcript.txt" \
  --output_root "/optional/projects/parent" \
  --llm_provider openai \
  --tts_provider openai \
  --speaker_name "Dr. Ada Instructor" \
  --dpi 150
```

### CLI flags

| Flag | Purpose |
|------|--------|
| `--pdf_path` | Explicit PDF. If omitted: repo root `Lecture_17_AI_screenplays.pdf`, else search for folder `GenAI - hw7 - Agentic Video Lecture Pipeline` upward. |
| `--transcript_path` | Instructor transcript/captions → regenerates **`style.json`**. If omitted, existing `style.json` must be present. |
| `--output_root` | Parent for `projects/` (default: `<repo>/projects`). |
| `--llm_provider` | `openai` or `anthropic` (vision-capable models). |
| `--tts_provider` | `openai` (API), `gtts` (network; no key), or `edge` (Microsoft Edge TTS). |
| `--speaker_name` | Used on **slide 1** so narration includes a **self-introduction** and short topic summary. |
| `--dpi` | Rasterization resolution for slide PNGs. |

Each run creates **`projects/project_YYYYMMDD_HHMMSS/`** with JSON outputs, `slide_images/`, `audio/`, and the final **`<pdf_stem>.mp4`**.

## Agent behavior (assignment-aligned)

- **Slide description agent**: For each slide, the model sees the **current slide image** and **all previous slide descriptions** (non-trivial chaining) and appends to `slide_description.json`.
- **Premise agent**: Reads the full `slide_description.json` → `premise.json`.
- **Arc agent**: Reads `premise.json` + `slide_description.json` → `arc.json` consistent with both.
- **Narration agent**: For each slide, the model sees the **slide image**, **`style.json`**, **`premise.json`**, **`arc.json`**, **full `slide_description.json`**, and **all prior narrations**; writes **`slide_description_narration.json`** with both descriptions and narrations. **Slide 1** must include self-intro (using `--speaker_name`) and a short lecture summary.

## TTS modularity

Implementations live in `lecture_agents/audio_tools.py`:

- **`openai`**: OpenAI Speech API; long text is **split**, synthesized per chunk, merged with **pydub** into one MP3 per slide.
- **`gtts`**: Google Translate TTS; same chunking/merge pattern.
- **`edge`**: `edge-tts` output; re-encoded to MP3 with ffmpeg when available.

## Video assembly

`lecture_agents/video_tools.py` uses **ffmpeg**:

- Per slide: still image loop + MP3, **`-shortest`** so segment length matches audio (avoids long silent tails).
- Video is scaled to **even** width/height (`scale=trunc(iw/2)*2:trunc(ih/2)*2`) so **libx264** accepts arbitrary slide dimensions.
- Concat: **concat demuxer** with stream copy into the final MP4.

## Troubleshooting

- **`ffmpeg` not found**: Install ffmpeg on `PATH`, or rely on **`imageio-ffmpeg`** (installed via `requirements.txt`); the code resolves a bundled binary when needed.
- **OpenAI errors**: Check `OPENAI_API_KEY` and billing; vision model access.
- **Anthropic errors**: Ensure model supports images; update model id in `llm_client.py` if your account uses a different snapshot.
- **pydub can't read mp3**: Install ffmpeg (pydub uses it for many formats).

## License

Provided for coursework; adapt as needed for your institution’s policies.
