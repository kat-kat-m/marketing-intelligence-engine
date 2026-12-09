# Changelog

Dated build notes. Current behaviour is described in [BUILD-RULES.md](BUILD-RULES.md).

## 9 December 2026 · Hosted demo, rolling dates and guided flow

- Private workspaces on the hosted demo: each visitor gets their own data, cleared after a few hours. Local runs still save to this computer.
- The demo always plans the current month. Sample dates and written dates (such as the sale name and launch terms) move forward together, so the story stays the same. The planning window now comes from the workbook's `planning_month` setting instead of a fixed November 2026.
- Clearer flow: plain step names (Gather evidence, Set direction, Review plan, Create content, Learn), a short "what to do here" guide on every step, a key-facts summary in step 1, a one-click **Build the demo plan now**, **Restart the demo**, and primary "Continue to step N" buttons.
- About page rewritten around one path: **Try the demo** or **Use my own company**. The engine opens on the demo by default.

## 20 November 2026 · AI layer, listening and Learn

- Optional evidence-grounded AI drafting (rationale, copy, testable prediction) with citation and number checks. AI output is saved as a new version and clears approval. Bulk drafting skips approved proposals.
- Listening: read RSS/Atom feeds and pages into dated observations; AI summaries with verbatim-quote checks; import from n8n or JSON/CSV files; observations support company proposals and AI evidence.
- Learn (step 5): results CSV import pinned to proposal versions, baseline comparisons, prediction checks, fictional demo results, and next questions sent back to Listening.
- Clean-up: unused code removed, global CSS moved to styles.py, absolute page paths, pinned dependencies (incl. Pillow, anthropic), first-run setup in launchers, macOS/Linux run.sh, CI workflow, README and docs folder.

## Earlier milestones (from the original START-HERE notes)

### Inputs and proposal review update

Company products now support Excel (.xlsx), CSV, exported JSON feeds, and manual entry. Required fields remain product_id, name, audience and description. Optional inventory_count excludes zero-stock products from new suggestions. Live inventory/booking sync remains a provider-specific future integration.

External sources require only a URL. Names default to the domain; product association and notes are optional. No metadata or content is fetched yet. Only notes explicitly linked to a product contribute to its proposals.

Both workspaces offer Email, Instagram, Facebook, TikTok, X (Twitter), LinkedIn and SMS as planning channels. Existing entries are retained; selecting new channels affects new suggestions. Cards show the proposal rationale and facts with approve/reject/feedback actions. Editing opens a modal. Rejections retain version history; feedback is saved separately and does not automatically regenerate proposals.

### Company-neutral workspace (27 October 2026)

The app starts with **Set up your company**. Save a company name and industry, then import a CSV with `product_id,name,audience,description` using the downloadable template. Add blog or publication URLs with manual research notes linked to products. URLs are saved references, not fetched feeds.

Choose an objective, audience, channels, date range and publishing days under **Strategy & controls**. The initial rules-based planner rotates products across the chosen schedule and includes relevant manually entered research notes. Brand guidance is saved for review/future drafting, not used to generate copy. Review, edit, approve and download the calendar in the final step. Changed data or controls mark existing entries stale; rebuilding adds missing slots and keeps previous entries.

The company workspace uses `company.sqlite`; **Try a demo workspace** retains the original travel example in `planner.sqlite`. This is one local company workspace plus a separate demo, not a hosted multi-company service. Automatic blog/RSS retrieval, CRM, sales-system and campaign-performance connectors remain future integrations.

### Marketing calendar planner

### Open the app
Double-click `Open Planner.cmd` in this folder. Keep its window open while using the app. The app opens in your browser at http://127.0.0.1:8501.

The original upload screen is now the **Inputs / starter screen** tab. The **Calendar planner** tab contains the November 2026 planner.

### Use the planner
1. Set social and email frequency and click Save frequency.
2. Click Generate / add missing suggestions. Existing entries, edits and approvals remain intact.
3. Switch between List and Month views. Select an entry below the calendar to edit, move or replace it.
4. Review its synthetic sources, product facts, offer and terms. Save your edits, then enter a reviewer name and approve the saved entry.
5. Upload a revised workbook in Inputs. Invalid imports keep the prior data. Changed inputs flag all entries stale, conservatively clearing approvals. Review and save each entry before approving again.

Edits, reviewer names, approval times, versions, deletions and inputs are saved locally in `planner.sqlite`. The file is excluded from Git. Calendar CSV downloads are for review and may contain drafts.

Weeks run Monday–Sunday with partial boundary weeks. Social frequency means concepts adapted to both Instagram and Facebook. Partial weeks are capped by their number of days. Frequency changes affect future additions; they do not delete existing entries. Deleted suggested slots can be proposed again on regeneration.

### Rules and limits
Active sale commitments take priority, followed by launches, product opportunities and synthetic signals in remaining slots. Campaign offer and terms come from the selected campaign. Sold-out trips are excluded; trips with three or fewer seats are excluded from generated acquisition suggestions. Products cannot be scheduled before launch or after their listed departure. Historical booked travellers are compared using the same definition across products; they do not reduce current departure inventory.

All sample business inputs and signals are fictional. No AI, live research, content generation, publishing or sending is connected. Approvals record a typed name locally and have no sign-in verification. Content generation with a separate approval stage is the next milestone.

Brand requirements are in `BRAND-AND-PRODUCT-UPDATES.md`.

### Developer checks
Run `.venv\Scripts\python.exe -m unittest -v test_planner` to check scheduling constraints, inventory, import validation, persistence and approval invalidation.

### Campaign alignment and sales overlays
- In the demo, open Intelligence → Campaign briefs to record wider brand, sale, launch or other campaigns. In the company workspace, open Wider marketing campaigns under data inputs.
- Record dates, teaser/launch/support/follow-up timing, markets, audiences, media, core message, approved claims, creative links, required supporting entries and explicit message conflicts.
- Calendar sidebar toggles control Sales periods overlay and Wider campaigns overlay. These are view settings only: hiding a sale does not remove or reschedule content. Demo workbook promotions apply to the US market.
- Date bars open the campaign context. Scope and market filters control which bars appear.
- New generated entries link to matching active briefs by date, market, channel and eligible products. For existing demo entries, use Link existing entries to matching campaigns; this marks changed entries for review.
- Edit a proposal to choose its market and campaign links. The proposal shows each campaign message, phase and restrictions. Review linked messages and restrictions before approval.
- Changed briefs flag related content stale, clear approval and preserve entry edits and campaign history. Alignment review flags missing required support, invalid links, explicitly conflicting campaign links and duplicate same-audience/day/channel entries.
- Required support counts identify gaps; they do not increase sending frequency automatically. Audience fit, wording and approved-claim compliance remain marketer checks. There is no automatic connection to ad platforms.

### Competitor selection and activity channels
The competitor report now has a saved watchlist. Travel workspaces receive rule-based suggestions with relevance notes; other businesses can add their own competitors. Remove hides a competitor without deleting observations, and Removed competitors provides Restore. Adding the same name restores its existing record rather than making a duplicate.
Email, Website promotion, Paid media and Social media are always visible as independent on/off channel toggles, including when there are no observations yet.

### Editable priorities
In Direction, drag the numbered priority rows or use the up/down buttons. The order is saved locally and affects new flexible suggestions. The first eligible campaign slot per channel/week remains reserved; launch dates, offer terms and inventory remain constraints. After two product stories, relevant signals can fill a remaining non-campaign gap. Preview suggestions to inspect the ranking without changing your saved calendar. Building adds missing entries only; it does not overwrite existing edits or approvals.

The month calendar now integrates date headings, campaign ribbons and content in the same day grid. Click a ribbon for campaign context or an entry for its proposal.

### Four-step workflow and campaign assets
The workflow is Intelligence → Direction → Plan → Assets. Advertising is optional: select Paid social, Paid search or Display advertising in Direction to reveal its frequency setting. Paid channels have separate concepts from organic social; no budgets are activated and no ads are published.

Intelligence → Company channels records company-owned social profiles and advertising account links. These records are not authenticated connections. Live data requires a separately authorized provider and a verified import path; Windsor.ai was identified as a possible integration, but no live connector has been configured in this local app. Do not store credentials or access tokens in account fields.

Assets lists current, approved calendar proposals. Drafts start from labelled fact-based templates and can include copy, destination links, creative/design links and a destination company account. Content approval is separate from calendar approval. Edits clear content approval; changes to the calendar or relevant campaign brief make assets stale and block export. Visual advertisements require a finished creative link before content approval. Downloads contain only current approved asset records and text files, with creative links and versioned provenance. Email HTML rendering, actual image/video creation, direct publishing and ad-platform activation are not connected.

### Visual email and social previews
Open Design preview in a proposal to see an email or social concept before creating a saved asset. Choose desktop/mobile width, upload a PNG/JPEG/WebP image (up to 8 MB), or add a direct HTTPS image URL. The Portugal demo includes an AI-generated illustrative coastal image, which is not a photograph of the actual itinerary.

In Assets, edit the copy and image fields, then click Update design preview. This updates a temporary preview only; Save draft and Approve asset remain separate actions. A company address and the eventual platform's unsubscribe handling must be added before a real email send.

Destination links support {product_id}, {campaign_id}, {channel}, {date}, {region} and {first_name}. The preview resolves and safely encodes these values. Optional campaign-tracking tags preserve existing query values. Test destination link shows the actual resolved URL and opens it in a new tab when clicked. The application does not perform an automatic HTTP availability check. Approved email downloads now also include a standalone HTML design preview; test it in your final email platform before use.
