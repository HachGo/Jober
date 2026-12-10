# job_get: Prototype and UI Design (prototype.md)

Version 0.1 · 2026-12-10
Related docs: [req.md](req.md) (requirement IDs), [develop.md](develop.md) (technical design)

This file describes every MVP screen with a wireframe, the visual style, and how interactions should feel. A designer can turn it into Figma; a developer can build directly from it.

---

## 1. Design principles

1. **Calm and fast.** Students are stressed during recruiting. The app should feel quiet, clean, and instant. No clutter, no ads.
2. **One glance, one action.** Each job card answers "should I care?" in 2 seconds, with one clear next action.
3. **The agent is visible but polite.** The agent explains *why* (match reason, "I remembered you only want Shanghai"), and asks before changing anything.
4. **Honest.** Always show the original source link and "last checked" time. Mark AI-written text.
5. **Native on Windows.** Respects Windows theme, uses Mica-like soft background, toast notifications, tray, keyboard shortcuts.

## 2. Visual style

### 2.1 Colors (design tokens)

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `bg` | #F7F8FA | #111317 | Window background |
| `surface` | #FFFFFF | #1A1D23 | Cards, panels |
| `border` | #E5E7EB | #2A2F37 | Card borders, dividers |
| `text` | #111827 | #F3F4F6 | Main text |
| `text-muted` | #6B7280 | #9CA3AF | Secondary text |
| `primary` | #4F46E5 (indigo) | #818CF8 | Buttons, links, selection |
| `primary-soft` | #EEF2FF | #1E1B4B | Selected nav, chips |
| `success` | #16A34A | #22C55E | High match, Offer |
| `warning` | #D97706 | #F59E0B | Deadline soon |
| `danger` | #DC2626 | #F87171 | Deadline today, Rejected |
| `vip` | #B8860B → #F5C542 gradient | same | VIP badge only |

Rule: color carries meaning. Indigo = action. Green / amber / red = match and urgency. Gold = VIP only.

### 2.2 Typography

- Font: **Microsoft YaHei UI** / **Segoe UI Variable** (system fonts, no download, sharp on Windows). Optional: HarmonyOS Sans SC bundled later.
- Sizes: 24 page title · 18 section title · 15 card title (semibold) · 14 body · 12 meta / labels.
- Line height 1.5 for body text.

### 2.3 Shape, spacing, motion

- 8 px spacing grid. Card padding 16. Gap between cards 12.
- Radius: 12 cards, 8 buttons and inputs, 999 chips.
- Shadow: very soft (`0 1px 2px rgba(0,0,0,.06)`), stronger only on hover.
- Motion: 150 to 200 ms ease-out. Cards fade + slide 4 px on load. No bouncing.
- Icons: lucide, 18 px, 1.75 stroke.

### 2.4 Window

- Default size 1200 × 780; minimum 960 × 640. Remembers size and position.
- Custom title bar (Tauri `decorations: false`) with Windows-style min / max / close buttons on the right; drag area across the top.

## 3. App layout

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ ● job_get        [ 🔍 Search jobs, companies...        Ctrl+K ]     ─  □  ✕ │
├────────────┬───────────────────────────────────────────┬─────────────────────┤
│            │                                           │                     │
│  ◉ Today   │            MAIN CONTENT                   │   AGENT PANEL       │
│  ☰ Jobs    │                                           │   (collapsible)     │
│  ▦ Tracker │                                           │                     │
│  ✎ Resume  │                                           │   Chat with agent   │
│  ◎ Memory  │                                           │   + memory hints    │
│  ⊕ Sources │                                           │                     │
│            │                                           │                     │
│            │                                           │                     │
│  ───────   │                                           │                     │
│  ★ Go VIP  │                                           │                     │
│  ⚙ Settings│                                           │                     │
│  (avatar)  │                                           │                     │
└────────────┴───────────────────────────────────────────┴─────────────────────┘
   200 px                     flexible                          340 px
```

- Left sidebar: navigation. Collapses to icons under 1100 px width.
- Right agent panel: open with the ✦ button or Ctrl+Shift+J. Hidden by default in MVP (chat is phase 2); in MVP it shows the "Tell me a rule" box and learned-pattern prompts.
- Ctrl+K: command palette (search jobs, jump to page, add rule).

## 4. Screens

### S1. Login (ACC-1, ACC-7)

```
┌──────────────────────────────────────────────┐
│                                              │
│               ● job_get                      │
│      Your AI agent for campus recruiting     │
│                                              │
│   ┌──────────────────────────────────────┐   │
│   │ +86 │ Phone number                   │   │
│   └──────────────────────────────────────┘   │
│   ┌──────────────────────┐ ┌────────────┐    │
│   │ SMS code             │ │ Get code   │    │
│   └──────────────────────┘ └────────────┘    │
│                                              │
│   [            Log in / Sign up           ]  │
│                                              │
│   ☐ I agree to the Terms and Privacy Policy  │
│                                              │
│   ─────────── or ───────────                 │
│   [ WeChat QR login ] (phase 2)              │
└──────────────────────────────────────────────┘
```

- Left half of window: a soft illustration / gradient with 3 short benefit lines. Right half: the form.
- "Get code" becomes a 60 s countdown. Errors show under the field, never as popups.

### S2. Onboarding (PRO-1~4), 3 steps

```
Step 1 of 3 · Your resume
┌──────────────────────────────────────────────────────────┐
│     ┌──────────────────────────────────────────────┐     │
│     │      ⇪  Drop your resume here (PDF / Word)   │     │
│     │             or  [ Choose file ]              │     │
│     └──────────────────────────────────────────────┘     │
│                No resume?  Fill in by hand →            │
└──────────────────────────────────────────────────────────┘

Step 2 of 3 · Check your profile   (AI filled this, please check)
┌──────────────────────────────────────────────────────────┐
│ School  [浙江大学        ]  Major [计算机科学     ]         │
│ Degree  [Master ▾]           Graduation [2027 ▾]          │
│ Skills  (Go ×) (Python ×) (MySQL ×) (Redis ×) [+ add]    │
│ Experience                                                │
│  ▸ 美团 · 后端开发实习 · 2025.06–2025.09         [edit]   │
│ Projects                                                  │
│  ▸ 分布式缓存系统                                  [edit]   │
│                                 [ Back ]  [ Looks good → ]│
└──────────────────────────────────────────────────────────┘

Step 3 of 3 · What are you looking for?
┌──────────────────────────────────────────────────────────┐
│ I want   (● Full-time 秋招/春招)  (○ Internship)  (○ Both)  │
│ Roles    (Backend ✓) (Data) (Product) (Algorithm) [+]     │
│ Cities   (上海 ✓) (杭州 ✓) (北京) (深圳) [+]                │
│ Companies(Big tech ✓) (Fintech) (SOE 国企) (Foreign)       │
│ Never show me  [ e.g. 外包, sales jobs...            ]    │
│                          ↑ saved as hard rules in Memory   │
│                                 [ Back ]  [ Show my jobs ]│
└──────────────────────────────────────────────────────────┘
```

- Step 1 → parsing shows a progress bar with live steps ("Reading resume… Found 2 internships… Found 12 skills").
- Step 3 → "Never show me" is the first taste of memory. Each entry becomes a hard rule chip.
- After finish: short celebration (confetti-free; a check mark animation) then go to Today.

### S3. Today (home) (FEED-1, NTF-1, MEM-4)

```
┌───────────────────────────────────────────────────────────────┐
│ Good evening, Eric                         Thu, 10 Dec         │
│ 12 new jobs for you · 3 deadlines this week                    │
│                                                                │
│ ┌ ⚠ Deadlines soon ─────────────────────────────────────────┐ │
│ │ 字节跳动 · 后端开发 2027届   Tomorrow    [Open] [Applied ✓] │ │
│ │ 招商银行 · 金融科技岗          in 3 days  [Open]             │ │
│ └───────────────────────────────────────────────────────────┘ │
│                                                                │
│ ┌ ✦ Agent noticed ─────────────────────────────────────────┐ │
│ │ You hid 6 sales jobs this week. Stop showing sales jobs?   │ │
│ │                                   [ Not now ]  [ Yes ]    │ │
│ └───────────────────────────────────────────────────────────┘ │
│                                                                │
│ New for you                                     See all jobs → │
│ [JobCard] [JobCard] [JobCard] ...                              │
└───────────────────────────────────────────────────────────────┘
```

### S4. Jobs feed (FEED-1~5, FEED-8)

```
┌───────────────────────────────────────────────────────────────────────┐
│ Jobs                                              Sort: Best match ▾  │
│ (City ▾) (Type ▾) (Deadline ▾) (Company type ▾)  🔍 keyword   Reset   │
│ Rules on: 上海/杭州 only · no 外包   (from Memory, click to edit)      │
├───────────────────────────────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────────────────────────────┐ │
│ │ [logo] 腾讯 · 后台开发工程师                         ● 92% match   │ │
│ │        上海 · 2027届 · Full-time · Deadline 12-20 (10 days)        │ │
│ │        ✦ Your Go + Redis project fits their cache team needs.     │ │
│ │        Seen on 3 sites · checked 2 h ago                           │ │
│ │                                  [ Hide ]  [ ☆ Save ]  [ Apply ↗ ]│ │
│ └───────────────────────────────────────────────────────────────────┘ │
│ ┌───────────────────────────────────────────────────────────────────┐ │
│ │ [logo] 蚂蚁集团 · 服务端研发                         ● 87% match   │ │
│ │ ...                                                                │ │
└───────────────────────────────────────────────────────────────────────┘
```

**JobCard rules**
- Match badge color: ≥ 85 green, 70 to 84 indigo, < 70 grey.
- Deadline color: ≤ 1 day red, ≤ 3 days amber, else muted.
- "NEW" dot on cards since last visit.
- Hover: card lifts slightly, actions become full color.
- **Hide** opens a small menu: "Not interested" · "Wrong city" · "Don't like this company" · "Other". Reason feeds learning.
- Keyboard: J / K move, S save, H hide, Enter open detail, A open apply link.
- Infinite scroll, 20 per page. Skeleton cards while loading.
- Closed jobs: greyed, label "Closed", sorted to the bottom.

### S5. Job detail (FEED-6, FEED-7, RES-1)

Opens as a right-side drawer (720 px) over the feed, so the list position is kept.

```
┌─────────────────────────────────────────────────────────────┐
│ ← Back                                              ✕       │
│ [logo] 腾讯 · 后台开发工程师                  ● 92% match    │
│ 上海, 深圳 · 2027届 · Master+ · Deadline 2026-12-20          │
│ [ ☆ Save ]   [ ✎ Tailor my resume ]   [ Apply on official ↗ ]│
├─────────────────────────────────────────────────────────────┤
│ ✦ AI summary (AI-generated)                                  │
│  • Backend for WeChat Pay; Go or C++                         │
│  • Wants distributed systems experience                       │
│                                                              │
│ Why it matches you                                           │
│  ✓ Go, Redis  ✓ Distributed cache project  ✗ No Kafka shown  │
│                                                              │
│ Description / Requirements (original text)                   │
│  ...                                                         │
│ Sources                                                      │
│  • careers.tencent.com  · checked 2 h ago ↗                 │
│  • 牛客 link ↗  • school career site ↗                       │
│                                       ⚑ Report wrong info    │
└─────────────────────────────────────────────────────────────┘
```

### S6. Tracker (TRK-1~3)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Tracker                                             [ + Add job by hand ] │
├────────────┬────────────┬────────────┬────────────┬──────────┬──────────┤
│ Saved (8)  │ Applied (5)│ Test (2)   │ Interview 1│ Offer (0)│ Rejected │
│ ┌────────┐ │ ┌────────┐ │ ┌────────┐ │ ┌────────┐ │          │ (1)      │
│ │腾讯     │ │ │字节     │ │ │美团     │ │ │阿里     │ │          │          │
│ │后台开发 │ │ │后端     │ │ │笔试 12/14│ │ │一面 12/16│ │          │          │
│ │DDL 12/20│ │ │applied │ │ │19:00    │ │ │         │ │          │          │
│ └────────┘ │ │ 12/02  │ │ └────────┘ │ └────────┘ │          │          │
└────────────┴────────────┴────────────┴────────────┴──────────┴──────────┘
```

- Drag cards between columns (smooth spring, 150 ms). Moving to Test / Interview asks for the date → creates a reminder.
- Click card → small side panel for dates, notes, links.
- Offer column shows a subtle celebration on drop.

### S7. Resume tailor (RES-1~4)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Tailor resume for: 腾讯 · 后台开发工程师          2 of 3 free this month  │
├──────────────────────────────────────────────────────────────────────────┤
│ Gap report                                                                │
│  Missing from your resume: Kafka · Linux tuning     Strong: Go · Redis    │
│  Weak bullets: 2                                                          │
├────────────────────────────────┬─────────────────────────────────────────┤
│ Your original                  │ Suggested (AI-generated)                 │
│ "负责缓存模块开发"               │ "用 Go 设计并实现分布式缓存模块，         │
│                                │  支持 Redis 集群..."                      │
│                                │ Uses: 项目·分布式缓存系统                 │
│                                │      [ Reject ] [ Edit ] [ ✓ Accept ]    │
├────────────────────────────────┼─────────────────────────────────────────┤
│ ...                            │ ...                                      │
├──────────────────────────────────────────────────────────────────────────┤
│ Template: (Clean ●) (Classic ○)          [ Preview PDF ]  [ Export PDF ] │
└──────────────────────────────────────────────────────────────────────────┘
```

- Changed words highlighted in indigo in the suggestion.
- "Uses:" shows which real profile fact the suggestion is based on (honesty).
- When the free limit is reached, the Accept buttons stay, but "Tailor" opens the Upgrade dialog (S10).

### S8. Memory: "What I remember about you" (MEM-1~9)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Memory                                           Learning: [● On]          │
│ The agent uses these every time it searches, ranks or writes for you.     │
│ ┌──────────────────────────────────────────────────────────────────────┐ │
│ │ ✦ Tell me something… e.g. "No jobs in Beijing", "brief me at 9am"   │ │
│ └──────────────────────────────────────────────────────────────────────┘ │
│                                                                            │
│ Rules (always followed)                                                    │
│  ⛔ Only 上海 or 杭州                          you said · Dec 10  [✎] [🗑] │
│  ⛔ No outsourcing (外包) companies            you said · Dec 10  [✎] [🗑] │
│ Preferences                                                                │
│  ♥ Prefers big tech and fintech               you said            [✎] [🗑] │
│  ♥ Prefers Go over Java                       learned ✓ confirmed  [✎] [🗑] │
│ Instructions                                                               │
│  ⏰ Daily brief at 8:00 AM                    you said            [✎] [🗑] │
│  ✎ Modest tone in resume                      you said            [✎] [🗑] │
│ Facts about you                                                            │
│  🎓 Master, 浙江大学, 2027                     from resume        [✎] [🗑] │
│ Waiting for your OK                                                        │
│  ? Stop showing sales jobs?                   learned  [ No ] [ Yes ]      │
│                                                                            │
│                                         Delete all memory (danger)        │
└──────────────────────────────────────────────────────────────────────────┘
```

- Typing in the box → agent shows a preview chip: "Saved as **Rule**: hide jobs where city = 北京" with [Undo]. 
- Rules use a stop icon and stronger style; preferences are softer. This teaches the difference without words.
- Expired memories show greyed with "expired".

### S9. Sources (SRC-2~4)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Sources                                              2 of 3 free sources  │
│ ┌──────────────────────────────────────────────────────┐ ┌─────────────┐ │
│ │ Paste a careers page or job link…                    │ │ Add source  │ │
│ └──────────────────────────────────────────────────────┘ └─────────────┘ │
│                                                                            │
│ Preview (after paste)                                                      │
│  Found 6 jobs on campus.example.com                                        │
│   ☑ 数据分析实习生 · 上海 · DDL 12-30                                        │
│   ☑ 算法工程师 · 北京  (hidden by your rule: 上海/杭州 only)                  │
│   ...                              [ Cancel ]  [ Track this page daily ]  │
│                                                                            │
│ My sources                                                                 │
│  ● campus.example.com     6 jobs · checked 3 h ago        [⋯]             │
│  ● mp.weixin.qq.com/...   1 job  · one-time                [⋯]             │
│ Preset sources: 214 companies  (view list)                                 │
└──────────────────────────────────────────────────────────────────────────┘
```

- Preview step shows a live loading state: "Opening page… Reading jobs… Found 6".
- If extraction fails: friendly message + "Report this page" so we can add a parser.

### S10. Upgrade to VIP (PAY-1, PAY-2, PAY-5)

Modal dialog, 560 px wide.

```
┌──────────────────────────────────────────────────────┐
│                ★ job_get VIP                         │
│   Unlimited resume tailoring, sources, and alerts    │
│                                                      │
│              Free            VIP                     │
│ Resume tailor   3 / month    Unlimited               │
│ My sources      3            Unlimited, every 2 h    │
│ Instant alerts  –            ✓                       │
│ Agent chat      20 / day     Unlimited               │
│ PDF versions    1            Unlimited               │
│                                                      │
│  ( ○ Monthly  ¥__ )  ( ● Season pass 3 months ¥__ )  │
│                                                      │
│   [ WeChat Pay ]  [ Alipay ]                         │
│        ┌──────────┐                                  │
│        │   QR     │   Scan to pay · expires in 5:00  │
│        └──────────┘                                  │
└──────────────────────────────────────────────────────┘
```

- Prices left blank until decided.
- After payment: dialog shows a gold check, "You're VIP until 2027-03-10", and the locked action continues automatically.
- Never block the free core (feed, tracker, memory) behind VIP.

### S11. Settings (SET-1~5, NTF-3/5, ACC-6)

Sections in a single scroll page: Account (phone, plan, log out, delete account) · Appearance (theme, language) · Notifications (brief time, deadline alerts, sound) · Windows (start with Windows, close to tray, global shortcut) · Data & privacy (export, delete memory, privacy policy) · About (version, check for updates).

### S12. Tray and notifications (NTF-1/2/5)

```
Windows toast:
┌──────────────────────────────────────────┐
│ job_get                                  │
│ ⚠ 字节跳动 · 后端开发 closes tomorrow      │
│ [ Open ]   [ Mark applied ]              │
└──────────────────────────────────────────┘

Tray menu:  Open job_get · Today's brief · Pause notifications (1 h / today) · Quit
```

- Daily brief toast: "8 new jobs for you · 2 deadlines this week" → opens Today.
- Max 3 toasts per day unless the user is VIP with instant alerts on.

## 5. Empty, loading, and error states

| Place | Empty state text | Action |
| --- | --- | --- |
| Feed, no jobs match | "No jobs match your rules yet. Your rules might be strict." | [See my rules] |
| Tracker empty | "Save a job and it shows up here." | [Go to jobs] |
| Memory empty | "Tell me what you want, and I'll remember it." | Focus the input |
| Offline | Thin banner: "Offline, showing saved data" | Auto-retry |
| Server error | "Something went wrong. Try again." (no codes) | [Retry] |

Loading: skeleton blocks shaped like the final content, never spinners in the middle of the page.

## 6. Components list (for the UI kit)

AppShell · TitleBar · Sidebar · CommandPalette · JobCard · MatchBadge · DeadlineTag · FilterBar · Chip · RuleChip · Drawer · KanbanColumn · KanbanCard · DiffRow · UsageMeter · UpgradeDialog · Toast · EmptyState · Skeleton · MemoryItem · AgentPrompt (the "Agent noticed" card) · SourcePreview

## 7. Prototype next steps

1. Build these screens in Figma (or as a clickable HTML prototype) using the tokens above.
2. Test with 5 students: can they finish onboarding in under 3 minutes and find 1 job to save?
3. Adjust, then hand off to development (develop.md week 1).
