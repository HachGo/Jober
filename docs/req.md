# job_get: Product Requirements (req.md)

Version 0.1 · 2026-12-10 · Owner: Eric
Related docs: [develop.md](develop.md) (technical design), [prototype.md](prototype.md) (screens and UI)

---

## 1. Product in one sentence

job_get is a **Windows desktop AI agent** that collects job openings from many websites into one list, remembers each student's rules and preferences, and helps them tailor their resume for each job.

## 2. Problem

- Students check 5 to 10 sites every day (company campus pages, Boss直聘, 牛客, 实习僧, school career sites, WeChat articles).
- The same job appears on many sites. Deadlines are easy to miss.
- Students do not know what each job really wants, so their resume does not fit.
- Existing tools forget the user: every search starts from zero.

## 3. Goals and non-goals

**Goals (v1)**

1. One feed with all relevant campus jobs and internships, no duplicates.
2. Users can add any URL; AI pulls out the jobs.
3. The agent remembers the user's facts, rules, preferences, and instructions, and uses them everywhere.
4. Honest resume help per job (gap check and rewrites using only true facts).
5. Fast, simple, beautiful Windows app with login and Free / VIP plans.

**Non-goals (v1)**

- No recruiter or company side.
- No auto-apply (filling application forms for the user).
- No mass scraping of big job platforms (Boss直聘, 智联, LinkedIn). We link to them only.
- No Mac, mobile, or web app in v1 (planned later).

## 4. Users

| Persona | Description | Top need |
| --- | --- | --- |
| P1 Campus student | Year 3/4 or master's, 秋招 / 春招 | All jobs in one place, never miss a deadline |
| P2 Intern hunter | Year 1 to 3, wants internships | Track small sites and pasted links |
| P3 Weak-resume student | Not sure how to present experience | Gap check and rewrites per job |
| P4 Early career (later) | 1 to 3 years of work | Social recruiting (社招) jobs |

## 5. Priority and plan labels

- **P0** = must have for MVP launch. **P1** = soon after MVP. **P2** = later.
- **Free** / **VIP** = which plan gets the feature. "Free (limit)" means free users get a limited amount.

---

## 6. Functional requirements

### 6.1 Account and login (ACC)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| ACC-1 | Sign up and log in with phone number + SMS code | P0 | Free |
| ACC-2 | Log in by scanning a WeChat QR code | P1 | Free |
| ACC-3 | Email + password login (for global users) | P2 | Free |
| ACC-4 | Stay logged in for 30 days on the same PC; log out from settings | P0 | Free |
| ACC-5 | One account works on several PCs; data syncs from the cloud | P0 | Free |
| ACC-6 | Delete account and all data (PIPL) | P0 | Free |
| ACC-7 | User must agree to Terms and Privacy Policy at sign up | P0 | Free |

Acceptance: a new user can go from install to logged-in in under 60 seconds.

### 6.2 Onboarding and profile (PRO)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| PRO-1 | Upload resume (PDF, DOCX); AI fills the profile (school, major, degree, grad year, skills, experiences, projects, awards) | P0 | Free |
| PRO-2 | User can review and edit every profile field before saving | P0 | Free |
| PRO-3 | Choose targets: job types, cities, company types, internship / full-time, start date | P0 | Free |
| PRO-4 | Fill profile by hand if no resume | P0 | Free |
| PRO-5 | Profile parse finishes in under 20 seconds | P0 | Free |
| PRO-6 | Multiple base resumes (e.g. Chinese and English) | P1 | VIP |

Acceptance: after onboarding, the feed shows at least 10 matched jobs (if they exist in the database).

### 6.3 Agent memory and preferences (MEM): core feature

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| MEM-1 | Store memory types: fact, hard rule, soft preference, instruction, history, learned pattern | P0 | Free |
| MEM-2 | Hard rules (e.g. "only Shanghai", "no 外包") always filter the feed; never broken | P0 | Free |
| MEM-3 | User can add memory by typing in plain language ("I don't want jobs in Beijing"); AI turns it into a rule or preference and shows what it saved | P0 | Free |
| MEM-4 | Agent learns patterns from saves / hides; asks the user to confirm before saving ("Stop showing sales jobs?") | P0 | Free |
| MEM-5 | Agent never changes or deletes a hard rule without the user | P0 | Free |
| MEM-6 | "What I remember about you" page: list, edit, delete, pause learning, delete all | P0 | Free |
| MEM-7 | Memory can have an end date ("internships only until January") | P1 | Free |
| MEM-8 | Every AI feature (feed, brief, resume, chat) uses memory | P0 | Free |
| MEM-9 | Each memory shows where it came from (you said it / from resume / learned) | P0 | Free |

Acceptance: if the user says "no jobs in Beijing", zero Beijing-only jobs appear in the feed or brief afterwards.

### 6.4 Job sources (SRC)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| SRC-1 | Preset sources: official campus pages of 200+ companies at launch | P0 | Free |
| SRC-2 | User pastes a URL; app shows extracted jobs in under 30 seconds; user confirms | P0 | Free (3 sources) / VIP (unlimited) |
| SRC-3 | Pasted list pages are re-checked automatically (Free: daily, VIP: every 2 hours) | P0 | Free / VIP |
| SRC-4 | Show "last checked" time on every source | P0 | Free |
| SRC-5 | Admin can review popular user sources and add them to presets | P1 | (admin) |
| SRC-6 | Respect robots.txt; no logged-in scraping; polite rate limits | P0 | (system) |

### 6.5 Job feed (FEED)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| FEED-1 | One ranked list of jobs; new since last visit on top | P0 | Free |
| FEED-2 | Card shows company, logo, title, city, job type, deadline, match score, one-line reason | P0 | Free |
| FEED-3 | Filters: city, job type, internship / full-time, deadline, company type, keyword search | P0 | Free |
| FEED-4 | Duplicate jobs from different sources show as one card with "seen on N sites" | P0 | Free |
| FEED-5 | Actions: save, hide (with optional reason), open official apply link | P0 | Free |
| FEED-6 | Job detail: full description, requirements, all source links, AI summary | P0 | Free |
| FEED-7 | "Report wrong info" button | P0 | Free |
| FEED-8 | Closed jobs are marked and moved down | P0 | Free |
| FEED-9 | Deeper match analysis (skill-by-skill) | P1 | VIP |

### 6.6 Application tracker (TRK)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| TRK-1 | Board with columns: Saved, Applied, Written test, Interview, Offer, Rejected | P0 | Free |
| TRK-2 | Drag a card to change status; add dates and notes | P0 | Free |
| TRK-3 | Status history is saved to memory (history type) | P0 | Free |
| TRK-4 | Add a job by hand that is not in our database | P1 | Free |

### 6.7 Notifications and daily brief (NTF)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| NTF-1 | Daily brief at a time the user chooses (default 8:00 AM): new matched jobs + upcoming deadlines | P0 | Free |
| NTF-2 | Windows notifications for deadlines (3 days and 1 day before) and test / interview dates | P0 | Free |
| NTF-3 | Instant alert when a high-match new job appears | P1 | VIP |
| NTF-4 | Email copy of the brief (optional) | P1 | Free |
| NTF-5 | App runs in the system tray; can start with Windows (off by default) | P0 | Free |

### 6.8 Resume tailor (RES)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| RES-1 | Gap report for a job: missing skills, weak bullet points, keywords | P0 | Free (3/month) / VIP (unlimited) |
| RES-2 | Rewrite suggestions shown side by side; accept / edit / reject each | P0 | Free (3/month) / VIP |
| RES-3 | AI only uses facts in the profile; never invents experience | P0 | (system) |
| RES-4 | Export tailored resume as PDF using 2+ templates | P0 | Free (1 version) / VIP (unlimited) |
| RES-5 | English resume generation | P1 | VIP |
| RES-6 | Cover letter | P2 | VIP |

### 6.9 Agent chat (CHAT)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| CHAT-1 | Chat panel; user can ask in plain language ("find data internships in Shenzhen like the Tencent one I saved") | P1 | Free (20 msgs/day) / VIP (unlimited) |
| CHAT-2 | Agent tools: search jobs, add source, save / hide job, tailor resume, update tracker, set reminder, add memory | P1 | Free / VIP |
| CHAT-3 | Agent shows which tool it used and asks before changing user data | P1 | (system) |
| CHAT-4 | Open chat with a global shortcut (default Ctrl+Shift+J) | P1 | Free |

### 6.10 VIP and payments (PAY)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| PAY-1 | Plans: Free, VIP monthly, VIP season pass (about 3 months) | P1 | - |
| PAY-2 | Pay with WeChat Pay or Alipay (QR code in app) | P1 | - |
| PAY-3 | VIP status checked on the server for every paid action | P0 | (system) |
| PAY-4 | Clear usage counters for limited features ("2 of 3 rewrites left this month") | P0 | Free |
| PAY-5 | Upgrade screen shows Free vs VIP comparison | P1 | - |
| PAY-6 | Order history and invoice (发票) request | P2 | VIP |
| PAY-7 | Promo codes / invite rewards (invite a classmate, get 7 days VIP) | P2 | - |

Note: payments need a registered business and merchant accounts. Until then, all features are free with limits (MVP = PAY-3 and PAY-4 only).

### 6.11 Settings and privacy (SET)

| ID | Requirement | Priority | Plan |
| --- | --- | --- | --- |
| SET-1 | Language: 简体中文 / English | P0 | Free |
| SET-2 | Theme: light / dark / follow Windows | P0 | Free |
| SET-3 | Notification settings, brief time | P0 | Free |
| SET-4 | Export all my data (JSON) | P1 | Free |
| SET-5 | Auto-update on / off (on by default) | P0 | Free |

---

## 7. Non-functional requirements

| Area | Requirement |
| --- | --- |
| Platform | Windows 10 (21H2+) and Windows 11, x64. ARM64 later |
| Install size | Installer under 20 MB |
| Speed | Cold start under 2 s; feed shows cached data under 0.5 s; fresh data under 1.5 s |
| Memory use | Under 250 MB RAM while idle in tray |
| Look | Consistent design system, light + dark, smooth (60 fps) animations; see prototype.md |
| Reliability | Backend uptime 99.5%; app works offline with cached data |
| Extraction quality | 95%+ of fields correct on a 200-job test set; deadline field 98%+ |
| Freshness | Preset sources checked at least daily; hourly in peak season (Aug to Oct, Feb to Apr) |
| Security | HTTPS only; tokens stored in Windows Credential Manager; VIP checks on server |
| Privacy | PIPL compliant: consent, data stored in China, delete on request, AI labels on generated text |
| Legal | ICP filing; AI service registration (using a CAC-filed model); signed installer |
| Accessibility | Keyboard navigation for all main actions; text scales with Windows settings |

## 8. Success metrics

| Metric | MVP target (spring 2027) |
| --- | --- |
| Weekly active users | 100 |
| Day-7 retention | 40% |
| Jobs saved per active user per week | 5+ |
| Users who set at least 1 hard rule | 60% |
| Free-to-VIP conversion (after PAY launch) | 3 to 5% |

## 9. Release scope summary

- **MVP (Feb 2027):** ACC-1/4/5/6/7, PRO-1~5, MEM-1~6/8/9, SRC-1~4/6, FEED-1~8, TRK-1~3, NTF-1/2/5, RES-1~4, PAY-3/4, SET-1/2/3/5.
- **Phase 2 (Mar to Jun 2027):** WeChat login, agent chat, VIP payments, instant alerts, English resume, 500+ companies.
- **Phase 3 (Jul 2027+):** mock interview, written test prep, Mac app, WeChat mini program, global.

## 10. Open questions

1. China only at launch, or English / global too?
2. Is the Free vs VIP split right? Prices?
3. Will a company be registered (needed for ICP, AI registration, payments)?
4. Who builds it, and which languages does the team know?
