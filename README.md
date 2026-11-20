# Marketing Intelligence Engine

**Turn business facts and market signals into a reviewed, evidence-backed marketing calendar, then learn from what happened.**

Most AI marketing tools generate content fast and leave the marketer to work out whether it is true. This engine works the other way round. Every proposal is tied to the records that justify it, AI drafts can only cite that evidence, and nothing leaves the workspace without two human approvals.

> Prototype · Python + Streamlit · Optional Claude API · Travel demo uses entirely fictional data

## The five-step loop

| Step | What happens |
|---|---|
| **1 · Intelligence** | Scan your website for a draft brand profile, import your product catalogue, record campaigns and competitors, and **listen**: read RSS feeds and pages (or pull from n8n) into dated observations linked to products. |
| **2 · Direction** | Choose objective, audience, channels, dates and rhythm. Rank planning priorities. Constraints such as launch dates, inventory and offer terms are always enforced. |
| **3 · Plan** | Review calendar proposals with their evidence. **Draft with AI** writes the rationale, copy and a testable prediction, citing evidence IDs like `[P03] [S01]`. Unknown citations and numbers missing from the evidence are flagged. Approve, reject or leave feedback; AI redrafts use your feedback. |
| **4 · Creative** | Turn approved proposals into email and social creative, preview it, approve it separately and export it. |
| **5 · Learn** | Import results from your email or social platform. Each result is pinned to the proposal version that ran and compared with a baseline. Learnings feed the next AI drafts and become new questions to listen for. |

## What makes it different

- **Grounded AI.** The model sees only the evidence for one proposal. Citations are checked, unsupported numbers are flagged, and quotes from sources must match the fetched text exactly.
- **Governance built in.** Two-stage approval (plan, then content), version history, staleness when inputs change, and AI output saved as a new version that always needs review.
- **Closed loop.** Signal → proposal with prediction → approved creative → result → next question. Results are labelled as observed, not causal.
- **Works without AI.** The rules-based planner, listening (plain extracts) and results loop all run with no API key.

## Run it

**Windows:** double-click `Open Planner.cmd`. **macOS/Linux:** `./run.sh`. The first run creates a virtual environment and installs dependencies. The app opens at http://127.0.0.1:8501.

Choose **Try a demo workspace** for the fictional travel company, or **Set up your company** to use your own data. Workspaces are stored in local SQLite files that are git-ignored.

### Turn on AI drafting (optional)

1. Get an API key from https://console.anthropic.com/.
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste in your key (or set the `ANTHROPIC_API_KEY` environment variable).
3. Restart the app. **Draft with AI** buttons appear in Plan, and Listening summarises sources.

Models default to `claude-sonnet-5-5` for proposals and `claude-haiku-5-5` for source summaries. Override them with `MIE_MODEL` and `MIE_FAST_MODEL`.

### Pull sources from n8n (optional)

Import `integrations/n8n/mie-listening-workflow.json` into n8n, list your feeds, and paste the webhook URL into **Listening → Import observations**. See [integrations/n8n/README.md](integrations/n8n/README.md).

## Project layout

```
app.py, app_pages/        Entry point, About page and engine router
company_workspace.py      Your-company workflow (steps 1–5)
demo_workspace.py         Fictional travel demo workflow (steps 1–5)
planner.py                Rules, constraints and SQLite store (demo)
ai_engine.py, ai_ui.py    Evidence-grounded AI drafting and its controls
listening.py, *_ui.py     Source reading, observation import and review
results_loop.py, learn_ui.py   Results import, learnings and next questions
campaign_*.py, asset_previews.py   Campaign briefs, creative and export
website_profile.py, editorial_profile.py   Safe website scan and voice extraction
integrations/n8n/         Optional n8n listening workflow
docs/                     Section rules, brand guide, changelog, go-to-market notes
test_*.py                 Unit tests (python -m unittest)
```

## Development

```bash
pip install -r requirements.txt pyflakes
python -m pyflakes *.py app_pages/*.py
python -m unittest -v
```

CI runs the same checks on every push. The AI and listening tests use fake responses, so they need no key or network.

## Status and limits

This is a working prototype, not a hosted service. There are no user accounts; reviewer names are typed, not authenticated. Nothing is published, sent or activated. Exports are for you to load into your own email or social tools. The travel demo's company, products, sales, signals and results are fictional.

See [docs/BUILD-RULES.md](docs/BUILD-RULES.md) for detailed behaviour by section.
