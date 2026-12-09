# n8n listening feed

n8n is used here as optional plumbing: it gathers sources on its side and the engine pulls the results in. The engine stays the place where evidence is reviewed and decisions are made.

## Set up

1. In n8n (cloud or self-hosted), choose **Import from file** and select `mie-listening-workflow.json`.
2. Edit the **Feed list** node with the RSS feeds you want to follow.
3. Activate the workflow and copy the production webhook URL (it must be HTTPS).
4. In the engine, open **Intelligence → Listening → Import observations from n8n or a file**, paste the URL and click **Pull from endpoint**.

The endpoint must return JSON shaped like:

```json
{"observations": [{"title": "...", "summary": "...", "link": "https://...", "observed_date": "2026-11-10",
                   "product_ids": ["P03"], "themes": ["food"], "quote": "optional exact words"}]}
```

Imported rows are deduplicated by link and title, marked **Imported** and unverified, and keep any status you already set in the app.

## Ideas for extending it

- Add an AI node before **Map to observations** to fill `product_ids`, `themes` and `quote`.
- Add review sites, Reddit or Google Alerts nodes to the same flow.
- Swap the webhook for a schedule that writes to a Google Sheet, and publish the sheet as CSV for upload.

Protect a public webhook with a hard-to-guess path or header authentication. Don't put customer personal data in observations.
