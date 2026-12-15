# job_get: Crawl Harness Design (harness.md)

Version 0.1 · 2026-12-10
Related: [develop.md](develop.md) §6 (crawl pipeline), [req.md](req.md) SRC-1~6, [sourcing.md](sourcing.md) (where to crawl, legal limits, dual-channel proposal)

---

## 1. Goal

Given any entry URL (a company's campus home page, a school career site, a job platform),
the software and an AI model **find individual job postings on their own**, extract them,
and learn how to do it again cheaply. No per-site code written by hand.

## 2. Principle: the model thinks, the code governs

| The model decides | The code enforces |
| --- | --- |
| What kind of page this is (home, list, detail, wall) | robots.txt on every page load |
| Which element leads toward jobs | 1 page load per host every 3 s |
| Which items are job postings (not filters, tabs, cities) | Bot walls end the site; never bypassed |
| What to try when an action does nothing | Stay on the seed's site; no login, no forms |
| Whether a result really is one posting (inspect_job) | Budgets: steps, tokens, clicks, inspections |
| When to stop, and why | Schema validation of everything the model returns |

Every tool call carries a required `thought`. The model must say what it sees and what it
expects, which keeps it reasoning step by step, and makes every run readable afterwards.

## 3. Layers

```
server/jobget/crawl/
  policy.py   CrawlPolicy: robots, pacing, bot-wall detection, site scope, Budget
  browser.py  Browser: Playwright; Observation (text + numbered elements); Outcome of actions
  tools.py    The 11 tools (JSON schemas) + Toolbox that executes them; SiteState
  agent.py    Tool-use loop: messages, context compaction, budget reminders, trace
  recipe.py   Recipe: derive from verified results, save, replay without the model
  harness.py  run_site(): recipe -> (agent if needed) -> verify by extraction -> save recipe
  pager.py    Coverage: learn how a list reveals more jobs, walk all pages, resolve items
server/jobget/pipeline/
  ingest.py   crawl_source(): harness -> change check -> extract -> validate -> dedup -> close
  runner.py   import_seeds(), due_sources(), crawl_batch() (one browser per batch)
server/jobget/workers/celery_app.py   beat: enqueue due sources every 10 min; crawl task
server/jobget/extractors/
  fetch.py, clean.py, llm_extract.py   page fetch, HTML -> text, detail extraction
server/jobget/core/llm.py              LLMClient: JSON mode + tool calling (Qwen / DeepSeek)
server/scripts/discover.py             batch runner + report (the harness eval)
server/scripts/eval_extract.py         field-level extraction accuracy vs labels
```

Dependencies point one way: harness → agent → tools → browser → policy. The model is only
reachable through `LLMClient`, so providers and models can be switched per task.

## 3a. Architecture map

Interactive version (whiteboard): https://claude.ai/artifact/CLqkUo4deKAE4AsATfuvYZ

```mermaid
flowchart LR
    seed([Seed URL]) --> known{Recipe for this site?}
    known -- yes --> replay[Recipe replay<br/>list page + setup clicks + detail URL pattern<br/>no navigation model calls]
    known -- "no / replay found nothing" --> llm
    replay -- detail URLs --> verify
    subgraph agent [Agent loop: only when no recipe works]
        llm["AI model thinks<br/>every tool call carries a thought:<br/>what I see, what I expect, fallback"]
        tools["Toolbox: click, hover, open_url, scroll, go_back,<br/>find_elements, collect_jobs, network_data,<br/>add_job_urls, inspect_job, finish<br/>(remembers where each URL came from)"]
        browser["Browser (Playwright)<br/>page to visible text + numbered elements<br/>keeps the page's background JSON;<br/>clicks through guide/chat overlays (Esc, then the element's own handler);<br/>login redirects = login_wall (never log in)"]
        ctx["Context manager<br/>newest observation in full, older ones as URLs<br/>+ recent-actions memory"]
        llm -- "tool call + thought" --> tools
        tools -- action --> browser
        browser -- "outcome + observation" --> ctx
        ctx -- next turn --> llm
    end
    tools -- "finish: candidate URLs" --> verify["Verify: open each detail page,<br/>extract fields with the model,<br/>is it one posting?"]
    verify -- verified --> out[(Postings + saved recipe)]
    out -- "scheduled crawl" --> pager
    subgraph pipe [Ingest pipeline: Celery, per source]
        pager["Model decides once how the list reveals more<br/>(next / page numbers / scroll); code tests it"]
        tpl{"Card list: are the cards plain links (each lands on its href)?<br/>else does the list's own JSON explain the clicked URLs?<br/>(field → URL template, code-verified)"}
        walk["Walk every page: one click per page;<br/>detail URLs from the template, else click each card;<br/>URLs canonical: no tracking / empty params;<br/>keeps what the list shows per job (card text / data record)"]
        hash{"Visible text hash seen before?<br/>(the site's furniture lines left out;<br/>pages known not to be postings count too)"}
        furn{"Only a few lines differ from the stored text?<br/>model judges: furniture (counter, sidebar)<br/>or the posting changed; furniture shapes<br/>are remembered in the recipe"}
        extract["Model extracts new / changed pages<br/>(page text + the job's list entry as evidence:<br/>cities, class, dates the page leaves out)"]
        valid[Validate: confidence, stale dates, URLs]
        dedup["Company + dedup: same URL = same job;<br/>new company name: model judges if it is a known<br/>employer of this site under another name (alias, asked once);<br/>across sources only: company, type, cities, title"]
        close["Close jobs missing twice from every source<br/>(only after a complete walk: a capped or empty walk,<br/>a page that failed to load, or a site that stopped<br/>answering never counts as missing)"]
        book["Source bookkeeping: recipe in DB,<br/>failures back off (wait 2x, 4x, 8x interval),<br/>5 failures = broken, sudden 0 = alert"]
        pager --> tpl --> walk --> hash
        hash -- no --> furn
        furn -- "posting changed / new page" --> extract --> valid --> dedup
        furn -- "furniture only: small model call" --> dedup
        hash -- "yes: no model call" --> dedup
        dedup --> close --> book
    end
    book --> db[(Postgres: jobs, job_sources, sources)]

    classDef model fill:#dbeafe,stroke:#2563eb
    classDef output fill:#dcfce7,stroke:#16a34a
    class llm,verify,pager,extract,dedup,furn model
    class out,db output
```

Code-enforced rules wrap every arrow above: robots.txt on each page load, 3 s per host,
stop at bot walls (never bypass), stay on the seed site with no login, budgets (steps,
tokens, clicks, inspections), and result gates (no `ok` without a verified posting; two
different URLs with identical content count as a stale view, not two jobs).

## 4. What the model sees and can do

**Observation** (never raw HTML):

```
URL / TITLE / BLOCKED (if any)
VISIBLE TEXT (first 2,500 chars)
ELEMENTS (N total, showing 150):  [12] link | 职位 | https://...   [40] click | 后端开发 | 上海 | 校招
```

Elements: every `<a href>`, plus the outermost element with `cursor: pointer` (the card,
not its inner spans), buttons and `role=button/link/tab`. Numbered in document order.

**Tools**

| Tool | Effect | What the model gets back |
| --- | --- | --- |
| `click(element)` | Click, stay where it leads | Outcome (navigated / new_tab / changed / no_effect / error) + new observation |
| `open_url(url)` | Load a URL on this site | Outcome + observation |
| `scroll()` | Load lazy content | Outcome + observation |
| `hover(element)` | Open a menu that only appears on mouse-over | Outcome + observation |
| `go_back()` | History back | Outcome + observation |
| `find_elements(keyword)` | Search all elements, not just the 150 shown | Matching elements |
| `collect_jobs(elements, click_on)` | Resolve list items to detail URLs (href, new tab, or navigation), return to the list; `click_on: title` clicks the title inside a card | Per item: URL or why not |
| `network_data(keyword)` | Summarize JSON the page fetched in the background (largest list, its fields, two samples) | Lists the page already loaded |
| `add_job_urls(urls)` | Add detail URLs the model built from that data | Accepted / rejected per URL |
| `inspect_job(url)` | Open + extract one result | "looks like one posting" + key fields |
| `finish(outcome, summary)` | End the site | - |

Outcomes are explicit so the model can reason about failure: a `no_effect` click is
reported as such, and the prompt tells it not to repeat it.

**Context**: only the newest observation is kept in full; older ones shrink to their URL.
Near the step limit the loop appends "N steps left, wrap up".

## 5. Recipes: pay for navigation once

After a run, the verified detail URLs become a recipe:

```json
{ "list_url": "https://jobs.bytedance.com/campus/position",
  "detail_pattern": "^https://jobs\\.bytedance\\.com/campus/position/\\d+/detail$",
  "item_sig": "div.listItems>a.positionItem", "item_kind": "link", "learned_from": 5 }
```

Scheduled crawls replay the recipe with no navigation model calls (only extraction of new
pages). If replay finds nothing (site redesign), the harness runs the agent again and
re-learns it. Recipes live in `data/recipes/` now and move to the `sources` table in week 3.

## 6. Evaluation

Two separate scores, because they fail for different reasons:

1. **Discovery** (`scripts/discover.py`): per seed site, did the agent reach real postings?
   Metrics: sites ok (≥3 verified postings), precision (verified / collected), steps,
   tokens, seconds. Every run's full trace (thoughts, actions, outcomes) is saved.
2. **Extraction** (`scripts/eval_extract.py`): field accuracy against hand-checked labels
   on the saved page snapshots. Gate: 95% overall, 98% deadline (develop.md §15).

## 7. Results

### 7.1 Discovery (15 seed sites, DeepSeek `deepseek-chat`)

| Run | Change | Sites ok | Valid postings | Navigation tokens |
| --- | --- | --- | --- | --- |
| v0 | One-shot page classifier (no agent) | 2/11 | - | - |
| run 1 | Agent + tools | 3/15 | - | 774k |
| run 2 | `wait_for_timeout` instead of `time.sleep` (events were frozen); popup listener fix; per-page extraction errors | 12/15 | 59/65 (91%) | 373k |
| run 3 (agent, `--no-recipe`) | Finish gate; page-data fallback (Huawei 0/5 → 5/5); fresh load for hash routes; identical-content check; extraction prompt v2 | 13/15 | 64/64 (100%) | 354k (median 84 s/site) |
| run 3 (recipe replay) | Same code, replaying the recipes learned above | 13/15 | 63/65 (97%) | **0** (median 56 s/site) |

| run 4 (agent, 12 **unseen** sites, `seeds_holdout.txt`) | `hover` tool; URLs opened from the list keep their origin (so they are replayable); nested page data | 7/7 reachable (3 robots, 2 bot walls) | 34/35 (97%) | 488k + 195k (rerun of 4 fixed sites) |

The two sites that are not `ok` are the classified ones below, so every reachable site now
works from scratch. In replay, 2 SJTU items were correctly rejected (a job-fair notice,
confidence 0.3, is not a posting). Extraction costs ≈2.3k tokens per posting in both modes.

Failures that are classified, not bugs: Baidu loads, then blanks itself (automation
detection: `blocked`, not bypassed); ZJU is unreachable from this network (`unreachable`).

### 7.2 Extraction accuracy (hand-labelled snapshots)

Labels: `data/eval/labels.jsonl` (50 pages, 13 sites, used to write the prompt) and
`data/eval/labels_holdout.jsonl` (24 other pages, labelled afterwards, never used for tuning).
Fields a page cannot answer exactly (multi-position announcements, 50+ city lists) are listed
in the label's `skip`; equally valid answers in its `alt`.

| Prompt | Dev set (50 pages, 440 fields) | Holdout (24 pages, 213 fields) |
| --- | --- | --- |
| `extract_detail_v1` | 98.4% (degree 91.7%) | 98.6% |
| `extract_detail_v2` | 100% | 100% |

v1's errors were all one of four kinds: a degree filled in when the page names none, a
publish date taken as a deadline, a graduation window ("2026-10-01 至 2027-09-30") not
turned into the class of 2027, and a legal entity from the footer used as the company. v2
asks the model to quote its evidence for degree, graduation year, deadline, cities and
salary first, and to derive each field only from that quote, plus explicit rules for those
four cases. It costs about 25% more tokens (≈1,750 in + 410 out per page).

### 7.3 Bugs the evaluation found in the harness

- **Hash-routed sites showed the previous job.** `page.goto()` to a URL that only changes
  `#...` keeps the document; JD's app kept rendering the old posting, so four different
  URLs were "verified" with the same content (and 2 labels were first written against stale
  pages). Fix: such navigations load a fresh document; and `inspect_job` now rejects a page
  whose content is identical to another URL's.
- **Detail pages that fetch data but never render it** (Huawei): the posting body exists only
  in the page's own XHR JSON. Extraction now also reads the JSON the page loaded (no extra
  requests) when visible text alone is not a posting.

### 7.4 Round 4: generalization to unseen sites

12 sites never used while building the harness (company campus sites, a school career
site, platforms). First run: 5 ok. The failures were all general gaps, fixed without any
site-specific rule:

- Job lists behind hover-only menus (Hikvision): new `hover` tool. The model chose it on its
  own ("the dropdown text isn't in the element list") and reached the list in 8 steps.
- Postings whose duties are nested in the page's data, one entry per job direction (BYD):
  the page-data fallback now looks for prose anywhere in a record, not only at its top level.
- Lists solved by clicking cards one at a time and adding the new-tab URLs (Ant Group,
  miHoYo) produced no recipe, because added URLs were treated as model-made. The toolbox now
  remembers which list item each opened URL came from, and recipes also use collected items
  that share the verified URL shape.

After the fixes all 7 reachable sites work and save a recipe. Robots refusals (Kuaishou,
PDD, Fudan) and bot walls (Yingjiesheng, State Grid) are reported as such and not crawled.
Also found: `#` in seed files was read as a comment, cutting `https://jobs.mihoyo.com/#/campus`
(`parse_seeds` now treats `#` as a comment only at line start or after a space).

### 7.5 Round 5: the whole list, not five postings

`run_site(..., full=N)` walks the learned list to the end (up to N items). The model looks
once at the list page (the elements right after the job items, plus the page end) and says
how more jobs appear: a next / load-more control, page-number buttons, or infinite scroll,
and the total the site states. The code clicks it once and keeps it only if new job items
appear; a stated total is kept only if that phrase is really on the page. Replays need no
model. Bugs found and fixed on the way:

- After `goto`, the old observation was still used, so its element numbers pointed at the
  previous page: `goto` now drops it.
- The model picked page button "2" (it is the next page); replay then looked for "2" again on
  page 2. Page-number pagers are a kind of their own ("click N+1"); old recipes upgrade.
- Hash-routed lists keep their page when you `goto` the same `#` URL (JD stayed on page 2,
  0 of 14 cards resolved): any `#` URL of the current document now loads fresh (25/25).
- ByteDance's pager was hidden from the model by 120 footer links; the window now starts
  right after the last job item.

- ByteDance's pager still failed: the model chose "下一页" correctly, but an "AI assistant"
  guide layer covered the page and took the click. The browser now recognizes "<element>
  intercepts pointer events", presses Escape like a visitor, and if the layer stays, fires
  the element's own click handler. The agent is told which element covered its target.
- Pager labels that carry the page number ("下一页，当前第1页", Alibaba) were not found on
  page 2: controls are matched by label shape (digits ignored) plus structure.
- The same posting arrived under several URLs (`&tid=<per-click id>`, `?deptCodes=`): detail
  URLs are canonical now (tracking and empty query parameters dropped, hash routes kept).
- **Card lists from the list's own data.** Clicking every card cost ~14 s per job (Tencent:
  100 jobs in 1,422 s). Now the code clicks 5 cards spread over the first page, then looks
  in the JSON the list page loaded for the record field that, in one URL shape, gives every
  clicked URL (`post_detail.html?postid={postId}`). Query parameters that equal another
  field of the same record become slots too (Hikvision: `type={mergeType}`; frozen to the
  first example's value, 3 of 9 sampled pages said "cannot get this job"). The template must
  reproduce every clicked URL; on replay it must give at least 80% as many URLs as the page
  shows cards; if fewer than 2/3 of the sampled pages are postings it is dropped and the next
  crawl clicks again. Then each list page costs one click.
- Lists that redirect to a login page are reported as `login_wall` (the crawler never logs
  in; Ant Group's full list now needs a login, so only its public pages are used), and
  observing a page that is still navigating is retried (Tsinghua).

- A click can land and still time out: the page submits a form, the navigation waits in
  the 3 s pacing queue, and Playwright's "waiting for scheduled navigations" runs out
  (Tsinghua's next page was reported as a failed click). "click action done" now counts as
  clicked and the outcome is judged from what the page did.
- Cards that repeat their title in a hidden copy: the title click now targets the innermost
  *visible* match (Ant Group's card clicks timed out on the hidden one).
- Lists that show nothing until a button is pressed (Ant Group: "搜 索" on the full list):
  the agent's in-page clicks on the list page become the recipe's `setup` steps, replayed
  only when the list opens without job items (`open_list`, used by replay, pager learning,
  enumeration and template learning).

Coverage run (DeepSeek, cap 100 items per site, 20 sites, all from recipes):

| | before (run 1) | after |
| --- | --- | --- |
| Sites finished | 15 of 20 in 10,000 s (killed) | 20 of 20 in 1.5 h |
| Card lists read from list data | – | 15 sites |
| Tencent 100 jobs | 1,422 s | 168 s |
| ByteDance | 10 jobs, pager none | 100 jobs, 10 pages |
| Alibaba | 20 of 455 (stopped on page 2) | 100 (cap) |
| Xiaomi | 109 items, 54 URLs | 100 items, 100 URLs |
| Sampled detail pages that are postings | 93% | 164 / 174 = 94% |

Per site (after): Tencent, Meituan, JD, Xiaomi, Alibaba, Xiaohongshu, miHoYo, BYD, ByteDance,
Hikvision reached the cap of 100; Huawei 78/78 and Bilibili 83/83 (the whole list, matching
the stated total); NetEase 44 (all 5 pages); CMB 90 of 139; iguopin 94; SJTU 50; Didi 16
and China Mobile 11 (single-page lists). Invalid samples are mostly university boards that
list announcements next to jobs (SJTU 6/9, Tsinghua 2/5: exam-score notices are rightly
rejected) and Hikvision's frozen `type` (fixed above).

### 7.6 Round 6: the pipeline at scale (database, 27 sources)

Seeds imported with their learned recipes (`crawl.py --import ... --recipes`), then two
`--due` passes, cap 30 pages per source, DeepSeek. The browser for scripts and Celery
workers: `JOBGET_BROWSER_PATH=/usr/bin/google-chrome` when Playwright's own Chromium is not
installed.

| | pass 1 (empty database) | pass 2 (two days later) |
| --- | --- | --- |
| Sources crawled | 26 | 22 (policy-stopped ones are no longer scheduled) |
| Jobs | 527 new | 17 new, 40 updated, 482 unchanged |
| Navigation tokens | 91k (all from 1 site with no recipe) | 75k (the same site) |
| Extraction tokens | 1,373k | 302k (−78%) |
| Wrongly closed jobs | 0 | 0 (capped walks never count as missing) |

Source states after pass 1: Baidu and State Grid `blocked` (bot wall), Kuaishou, PDD and
Fudan `robots`, ZJU unreachable (stays active, counts a failure), yingjiesheng `failed`
(the agent found no job list) and still retried every day.

Data checks found three general faults, each fixed with a test:

- **Same-site merge.** Meituan's two different postings both titled "招聘实习生" became one job:
  the company + type + cities + title rule also ran within one source. Now two URLs of one
  site are always two jobs; the rule joins postings across sources only.
- **Company aliases.** "哔哩哔哩" and "bilibili" were two companies; no string rule can tell.
  A name a source has never produced before is now put to the model once, against that
  source's known employers ("same employer under another name? a subsidiary or brand is
  not"); yes becomes an alias, so the question is never asked again.
- **Unstable hashes on university boards.** 212k of pass 2's 302k extraction tokens were
  Tsinghua and SJTU pages re-extracted as "updated". Loading one Tsinghua page twice showed
  why: `浏览次数：2866` → `2868`. Fixed in round 7.

### 7.7 Round 7: furniture-aware change check, failure backoff, data repair

Fixes (each with a test), all general:

- **Furniture-aware change check** (`crawl/change.py`). A page that differs from its stored
  text in a few lines is put to the model once: furniture or a changed posting? Furniture
  line shapes go into the recipe's `noise` and out of the hash. Tsinghua learned
  `更新时间： #.#.# | 浏览次数：# | 二维码`.
- **Non-postings remembered** (`rejected_pages`): notices on university boards are skipped
  like unchanged postings instead of being extracted every crawl.
- **Failure backoff**: each failure in a row doubles the wait (max 8 intervals). yingjiesheng
  (75k navigation tokens per failed try) is no longer retried daily.
- **Card lists that are links**: Didi's cards are `<a href="#/job/<uuid>">`, but the agent had
  clicked titles, so every crawl clicked 16 cards. The harness now clicks two cards once; if
  each lands on its own href, the recipe becomes a link list. Didi: 587 s → 158 s.
- **A replay that starts with notices** looks one batch further down before calling the
  recipe broken (Tsinghua had been marked `failed`).
- **An empty walk is never complete.** Tencent's list once rendered late, the walk saw 0
  items, and close detection counted a miss on all 26 Tencent links (one more such blip would
  have closed them). Now `walk_complete` needs at least one item, and `open_list` looks again
  when a list shows no items yet.
- **Replay URLs are canonical** too. Alibaba's replay kept `?deptCodes=`, so the same page
  at two spellings tripped the stale-view guard: 5 pages extracted twice and rejected on
  every crawl.
- **A site that stops answering** (SJTU timed out on every page for a while): after 3
  unreachable pages in a row the crawl stops asking; those jobs count as still listed.
- Crawler errors record where they were raised; a failing detail page no longer fails the
  whole source; `crawl.py --notes` prints why pages were rejected or counted as changed.
- **Data repair** (`scripts/repair.py`) on the stored data: 2 same-site merges split; the
  model merged 3 aliases (bilibili → 哔哩哔哩, 阿里巴巴控股集团 → 阿里巴巴集团, 招商银行研究院 →
  招商银行) and kept 盒马, 京东物流, 网易有道, 淘天 apart.

| | pass 2 (round 6 code) | pass 3 (stores page texts) | pass 4 (round 7 code) |
| --- | --- | --- | --- |
| Extraction tokens | 302k | 301k | 146k |
| Tsinghua extraction tokens | 100k | 66k | 10k |
| Navigation tokens | 75k (yingjiesheng) | 0 (backed off) | 76k (yingjiesheng, due again) |
| Didi | 587 s | 297 s (link check) | 158 s |

Pass 4's remaining extraction: Alibaba/Ant re-extracting the same 5 pages (the canonical-URL
bug above, fixed after the pass), Meituan 20 "updated" pages (cause not recoverable from the
stored data; the notes now record changed lines), iguopin's new postings.

### 7.8 Round 8: the list entry as evidence

A detail page often leaves out what its list card shows: Tencent's detail page names
business groups but no city (the list data has `workCities`), Bilibili and Hikvision show
the city only on the card or behind a selector. After round 7, 98 of 594 jobs had no city.

- The walk keeps, per detail URL, what the list showed: the card's text for link and click
  lists, the list's data record (compact JSON) for template lists.
- Extraction prompt v3 receives it as `<list_entry>` after the page. Evidence may quote it
  ("list: workCities: 深圳,北京"); ids and codes are never decoded; the page wins when they
  disagree; the list entry alone never makes a page a posting.
- Writing the list-entry rule into the prompt shifted the model's company choice on two
  borderline pages (a business-unit prefix "小米汽车-…" on 小米招聘; a parent group in a job
  board's sidebar). The company rule now names both cases. Hand-labelled snapshots: v2
  99.5% / holdout 100%, v3 99.5% / 100% (deadline 100%).
- `scripts/repair.py --reextract-incomplete` clears the hash of links from an older prompt
  whose job lacks cities or a class, so the next crawl extracts them again with the list
  entry (299 links).

| Jobs without… | before | after one crawl |
| --- | --- | --- |
| cities | 98 of 594 | 47 of 611 (Tencent 29 → 6, Bilibili 30 → 5) |
| graduating class | 237 of 594 | 234 of 611 |

The graduating class stays empty where the posting gives no year at all ("应届毕业生",
"应届生" on Tencent, Huawei, CMB, Meituan): rule 2 keeps it null, which is right. Matching
(week 3) reads a null class on a campus posting as the current recruiting season. Hikvision
lists its cities only after a direction is chosen, so 24 of its jobs still have none.
The re-extraction pass cost 677k extraction tokens once.

## 8. Ingest pipeline (develop.md §6)

`crawl_source(db, source, ...)` runs the harness in full mode with the source's recipe from
the `sources.recipe` column, then for each detail page:

1. **Change check.** Hash of the page's visible text (not its background data, which carries
   timestamps and tracking payloads that change on every load). Seen before from this source:
   reuse the stored extraction, no model call. Not seen, but the page differs from its
   stored text in only a few lines (≤ 8 lines, ≥ 90% similar): the model judges whether the
   change is furniture (view counter, latest-news sidebar) or the posting. Furniture: keep
   the extraction, and remember the lines' shapes (digits masked, e.g. `浏览次数：#`) in the
   recipe's `noise`, so the hash leaves them out from then on. Bare number or date shapes
   are never furniture: they could be pay or a deadline. Pages that are not postings (a
   notice on a university board) are kept in `rejected_pages` with their hash and text, so
   they go through the same check and are not sent to the model every crawl.
2. **Extract** new or changed pages (prompt v3: the page text plus the job's list entry, the
   card text or the list's data record, as evidence for what the page leaves out; the page
   wins when they disagree), **validate** (confidence ≥ 0.5, deadline more
   than a year old dropped, http(s) links only), map the **company** by name or alias.
3. **Dedup.** The same URL with new content is the same posting, edited: its job is updated.
   Across sources: same company + job type + overlapping cities + title with campaign tags
   (【2027校招】, 27届秋招-, 急) removed. (The embedding rule joins in week 4.)
4. **Close detection.** A link missing from a crawl counts a miss; a job closes when every
   source has missed it twice in a row.
5. **Source bookkeeping.** Each failure in a row doubles the wait before the next try (at
   most 8 intervals); 5 failures in a row: `broken`; robots/bot wall: stop scheduling; had
   jobs, now lists none: `alert`.
6. **Repair.** `scripts/repair.py` applies the current rules to data stored under earlier
   ones: splits same-source merges, and runs the same-employer judgment over each source's
   employers.

Measured on Xiaohongshu (30 postings, crawled twice): first crawl 29 new jobs, 22k navigation +
61k extraction tokens; second crawl 29 unchanged + 1 newly listed job, **0** navigation and
**1.9k** extraction tokens. Two bugs found by that test: the first version hashed background
data too, so nothing was ever "unchanged"; and an edited posting whose title the model wrote
differently ("【2027校招】综合创意写作" vs "综合创意写作") became a second job.

Run it: `scripts/crawl.py --import seeds.txt --due`, or Celery:
`celery -A jobget.workers.celery_app worker -B --concurrency 1`.
