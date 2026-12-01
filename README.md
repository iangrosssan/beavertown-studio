# Beavertown Studio

A local-first creator studio that turns a topic into ready-to-publish social media posts: bilingual copy (English/Spanish), an AI-generated background, text overlays sized for each platform, and hashtags. It then publishes to Facebook and Instagram.

Everything runs on your own machine: text comes from a local [Ollama](https://ollama.com) model, images from Stable Diffusion (DreamShaper 8) on your GPU.

## The example account: Beavertown 🦫

The repo ships with **Beavertown**, a made-up account that posts fun, accurate facts about beavers. It's the demo brand used by the defaults, colors and tests. Its brand notes are in [`accounts/beavertown/brand.md`](accounts/beavertown/brand.md) and its colors in [`config/brand_tokens.json`](config/brand_tokens.json). Swap them for your own account.

## Quick start

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com), and an NVIDIA GPU with about 6 GB of VRAM for image generation.

```bash
git clone https://github.com/iangrosssan/beavertown-studio.git
cd beavertown-studio
uv sync --extra ui --extra gen

# one-time model downloads
ollama pull gemma4:e4b
uv run python -c "from diffusers import StableDiffusionPipeline as P; P.from_pretrained('Lykon/dreamshaper-8', variant='fp16')"

ollama serve            # in another terminal, if it isn't already running
uv run streamlit run ui/app.py
```

The text model is set in [`config/settings.json`](config/settings.json) (`content_model`, `hashtag_model`); any model you have pulled in Ollama works. The app loads the Stable Diffusion weights from the local cache only, which is why they're downloaded once up front.

## Creator Studio

The app is a step-by-step workstation. Each step is generated, reviewed, edited and approved before the next:

| Tab | What it does |
|---|---|
| 📝 Content | Headline, subline, caption and carousel slides in English and Spanish, from a topic and an intent. |
| 🖼️ Background | Stable Diffusion background from a **Subject** plus **Style / Mood / Palette / Detail** presets and a fixed seed. Every preset adds fixed words to the prompt, so changing one control changes only that aspect of the image. In Square view you drag and zoom to frame the square crop. |
| #️⃣ Hashtags | Bilingual hashtags that follow your topic and intent. |
| 🧩 Ensemble | Composes text overlays on the background for each platform and exports the session. |
| 🚀 Publish | Publishes to Facebook and/or Instagram (single image or carousel), or schedules on Facebook. |

Sessions are saved under `output/<date>_<topic>/` (copy, hashtags, prompts, background settings and crop, exports) and can be reloaded from the **Sessions** menu.

On the first run, with no sessions yet, the app installs the bundled example from [`examples/beaver-facts/`](examples/beaver-facts/), a real Beavertown post, and opens it. Content, background and hashtags are already approved, so you can go straight to 🧩 Ensemble to render it. The app's defaults (prompts, background controls, text position) reproduce the same example.

### Command line

```bash
uv run python main.py "How do beavers build dams?"   # --dry-run, --verbose
```

## Connecting Facebook and Instagram

Publishing uses the Meta Graph API with a Facebook Page token and the Instagram professional account linked to that Page. Credentials live in `accounts/<account>/.env`, which is git-ignored; see [`accounts/beavertown/.env.example`](accounts/beavertown/.env.example).

```bash
uv run python -m pubcore.connections meta setup --env accounts/beavertown/.env
uv run python -m pubcore.connections meta check --env accounts/beavertown/.env
```

The setup prompts for tokens in hidden input and writes the file with owner-only permissions.

Notes:
- Instagram can only pull images from a public URL, so the app uploads them as unpublished Facebook Page photos and hands Instagram their CDN link.
- Instagram's API has no scheduling, so scheduling is Facebook-only (10 minutes to 29 days ahead).

## Layout

| Path | Contents |
|---|---|
| `ui/` | Streamlit app (`app.py`, one module per tab) |
| `pipeline/` | Content, hashtags, background prompt builder, overlays, carousel, publishing |
| `packages/pubcore/` | App-agnostic publishing core: Meta and Telegram connections, Graph API connectors |
| `prompts/defaults/` | Prompt templates (edited copies go to the git-ignored `prompts/active/`) |
| `config/` | Model settings, brand colors, layouts, platform sizes |
| `accounts/` | One folder per account: brand notes and its git-ignored `.env` |
| `examples/` | The bundled Beavertown example session, installed on first run |
| `tests/` | pytest suite (no GPU or UI dependencies needed) |
| `.clauderules`, `.geminirules`, `.agents/` | Rules and skills for AI coding agents working on this repo |

## Development

```bash
uv sync           # base deps are enough for the tests
uv run pytest
```

CI runs the same on every pull request.

## License

Code: [MIT](LICENSE). Bundled fonts (Fraunces, Inter): [SIL Open Font License 1.1](fonts/OFL.txt).
