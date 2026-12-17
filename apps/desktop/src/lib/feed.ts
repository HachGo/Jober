/**
 * Feed, tracker and memory data for the screens.
 *
 * The APIs behind these screens (GET /feed, /jobs/{id}, /memories, PUT /user-jobs) land
 * in later weeks (develop.md §5, §16). Until then the dev build (`pnpm dev`) shows the
 * sample data below so the layouts can be reviewed; release builds show empty states.
 * When an endpoint lands, replace the matching hook body with a useQuery call.
 */

/** Sample data only in the dev loop, never in a release build. */
export const SAMPLE = import.meta.env.DEV

export type JobState =
  | 'new'
  | 'seen'
  | 'saved'
  | 'hidden'
  | 'applied'
  | 'test'
  | 'interview'
  | 'offer'
  | 'rejected'

export interface JobSource {
  name: string
  url: string
  /** Hours since this source last confirmed the job. */
  checkedHoursAgo: number
}

export interface FeedJob {
  id: string
  company: string
  team?: string
  title: string
  cities: string[]
  jobType: 'intern' | 'fulltime'
  gradYear: number
  degree: string
  /** Local date, YYYY-MM-DD; null when the posting gives none. */
  deadline: string | null
  /** Match score, 0–100 (develop.md §8). */
  score: number
  /** One-line reason written for this user. */
  reason: string
  state: JobState
  isNew: boolean
  summary: string[]
  matched: string[]
  missing: string[]
  requirements: string
  applyUrl: string
  sources: JobSource[]
  /** Tracker note, e.g. a test or interview time, shown under the card. */
  note?: string
}

export type MemoryType = 'fact' | 'hard_rule' | 'soft_pref' | 'instruction' | 'learned'

export interface MemoryItem {
  id: string
  type: MemoryType
  text: string
  source: 'user' | 'resume' | 'inferred' | 'system'
  confirmed: boolean
}

/* ---------- date helpers ---------- */

function startOfToday(): Date {
  const d = new Date()
  d.setHours(0, 0, 0, 0)
  return d
}

/** Local YYYY-MM-DD for today + n days (never toISOString, which is UTC). */
function inDays(n: number): string {
  const d = startOfToday()
  d.setDate(d.getDate() + n)
  const p = (x: number) => String(x).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

/** Whole days from today to a YYYY-MM-DD deadline (negative once it has passed). */
export function daysLeft(deadline: string | null): number | null {
  if (!deadline) return null
  const [y, m, d] = deadline.split('-').map(Number)
  const due = new Date(y, m - 1, d)
  return Math.round((due.getTime() - startOfToday().getTime()) / 86_400_000)
}

export type Level = 'danger' | 'warning' | 'muted'

/** Deadline badge colour: 1 day or less is red, within 3 days amber (develop.md §8). */
export function deadlineLevel(days: number | null): Level {
  if (days === null || days > 3) return 'muted'
  return days <= 1 ? 'danger' : 'warning'
}

export type MatchLevel = 'high' | 'mid' | 'low'

export function matchLevel(score: number): MatchLevel {
  return score >= 85 ? 'high' : score >= 70 ? 'mid' : 'low'
}

/** Short M-D form of a YYYY-MM-DD date. */
export function shortDate(date: string): string {
  const [, m, d] = date.split('-').map(Number)
  return `${m}-${d}`
}

/* ---------- sample data (dev only) ---------- */

const req = (lines: string[]) => lines.map((l, i) => `${i + 1}. ${l}`).join('\n')

function sampleJobs(): FeedJob[] {
  return [
    {
      id: 'tencent-backend',
      company: '腾讯',
      team: '微信支付',
      title: '后台开发工程师',
      cities: ['上海', '深圳'],
      jobType: 'fulltime',
      gradYear: 2027,
      degree: '硕士及以上',
      deadline: inDays(3),
      score: 92,
      reason: '你的 Go + Redis 分布式缓存项目，正好对上他们缓存组的要求',
      state: 'saved',
      isNew: true,
      summary: ['微信支付后台，Go 或 C++', '看重分布式系统经验', '上海、深圳都可以，硕士优先'],
      matched: ['Go', 'Redis', '分布式缓存'],
      missing: ['简历里没写 Kafka'],
      requirements: req([
        '2027 届本科及以上学历，计算机相关专业；',
        '熟悉 Go 或 C++，有扎实的数据结构与算法基础；',
        '了解分布式系统、缓存、消息队列者优先；',
        '有大型互联网公司实习经历者优先。',
      ]),
      applyUrl: 'https://join.qq.com/',
      sources: [
        { name: 'careers.tencent.com', url: 'https://careers.tencent.com/', checkedHoursAgo: 2 },
        { name: '浙江大学就业网', url: 'https://www.career.zju.edu.cn/', checkedHoursAgo: 5 },
      ],
    },
    {
      id: 'ant-server',
      company: '蚂蚁集团',
      title: '服务端研发工程师',
      cities: ['杭州'],
      jobType: 'fulltime',
      gradYear: 2027,
      degree: '本科及以上',
      deadline: inDays(1),
      score: 87,
      reason: '要求 Java 或 Go 二选一，你有一段支付相关实习',
      state: 'new',
      isNew: true,
      summary: ['支付核心链路的服务端开发', 'Java 或 Go 均可', '杭州'],
      matched: ['Go', '支付实习'],
      missing: ['没写过 Java 项目'],
      requirements: req([
        '2027 届本科及以上学历；',
        '熟悉 Java 或 Go 中的至少一种；',
        '对高并发、高可用系统有兴趣。',
      ]),
      applyUrl: 'https://talent.antgroup.com/',
      sources: [
        { name: 'talent.antgroup.com', url: 'https://talent.antgroup.com/', checkedHoursAgo: 1 },
      ],
    },
    {
      id: 'bytedance-backend',
      company: '字节跳动',
      team: '抖音电商',
      title: '后端开发工程师',
      cities: ['上海', '杭州'],
      jobType: 'fulltime',
      gradYear: 2027,
      degree: '本科及以上',
      deadline: inDays(1),
      score: 84,
      reason: '高并发方向，和你的缓存项目相关',
      state: 'applied',
      isNew: false,
      summary: ['抖音电商交易后端', '高并发、稳定性', '上海或杭州'],
      matched: ['Go', '高并发'],
      missing: [],
      requirements: req(['2027 届本科及以上学历；', '熟悉 Go / Java / C++ 之一；']),
      applyUrl: 'https://jobs.bytedance.com/campus',
      sources: [
        { name: 'jobs.bytedance.com', url: 'https://jobs.bytedance.com/', checkedHoursAgo: 1 },
      ],
      note: '已投递 · 12-02',
    },
    {
      id: 'cmb-fintech',
      company: '招商银行',
      title: '金融科技岗（软件开发）',
      cities: ['杭州'],
      jobType: 'fulltime',
      gradYear: 2027,
      degree: '本科及以上',
      deadline: inDays(3),
      score: 78,
      reason: '你说过偏好金融科技，这个岗位在杭州',
      state: 'new',
      isNew: true,
      summary: ['杭州分行科技部', '偏 Java 技术栈', '工作稳定'],
      matched: ['金融科技偏好'],
      missing: ['Java'],
      requirements: req(['2027 届本科及以上学历；', '计算机或相关专业。']),
      applyUrl: 'https://career.cmbchina.com/',
      sources: [
        { name: 'career.cmbchina.com', url: 'https://career.cmbchina.com/', checkedHoursAgo: 5 },
      ],
    },
    {
      id: 'meituan-backend',
      company: '美团',
      team: '到店事业群',
      title: '后端开发工程师',
      cities: ['上海'],
      jobType: 'fulltime',
      gradYear: 2027,
      degree: '本科及以上',
      deadline: inDays(9),
      score: 81,
      reason: '你在美团实习过，团队技术栈相近',
      state: 'test',
      isNew: false,
      summary: ['到店业务后端', 'Java 为主', '上海'],
      matched: ['美团实习'],
      missing: [],
      requirements: req(['2027 届本科及以上学历；']),
      applyUrl: 'https://zhaopin.meituan.com/',
      sources: [
        { name: 'zhaopin.meituan.com', url: 'https://zhaopin.meituan.com/', checkedHoursAgo: 3 },
      ],
      note: `笔试 · ${shortDate(inDays(2))} 19:00`,
    },
    {
      id: 'xhs-backend',
      company: '小红书',
      team: '社区',
      title: '后端研发工程师',
      cities: ['上海'],
      jobType: 'fulltime',
      gradYear: 2027,
      degree: '本科及以上',
      deadline: inDays(14),
      score: 76,
      reason: '社区推荐后端，用到 Redis 和消息队列',
      state: 'saved',
      isNew: true,
      summary: ['社区内容后端', 'Go 为主', '上海'],
      matched: ['Redis'],
      missing: ['消息队列'],
      requirements: req(['2027 届本科及以上学历；']),
      applyUrl: 'https://job.xiaohongshu.com/',
      sources: [
        { name: 'job.xiaohongshu.com', url: 'https://job.xiaohongshu.com/', checkedHoursAgo: 6 },
      ],
    },
    {
      id: 'netease-game',
      company: '网易',
      title: '游戏服务端开发',
      cities: ['杭州'],
      jobType: 'fulltime',
      gradYear: 2027,
      degree: '本科及以上',
      deadline: inDays(19),
      score: 68,
      reason: '服务端方向相关，但偏游戏业务',
      state: 'seen',
      isNew: false,
      summary: ['游戏服务器开发', 'C++ / Python', '杭州'],
      matched: ['服务端'],
      missing: ['C++ 项目'],
      requirements: req(['2027 届本科及以上学历；']),
      applyUrl: 'https://campus.163.com/',
      sources: [{ name: 'campus.163.com', url: 'https://campus.163.com/', checkedHoursAgo: 8 }],
    },
    {
      id: 'bilibili-go',
      company: '哔哩哔哩',
      team: '直播技术部',
      title: 'Go 开发工程师',
      cities: ['上海'],
      jobType: 'fulltime',
      gradYear: 2027,
      degree: '本科及以上',
      deadline: inDays(24),
      score: 89,
      reason: '明确要 Go，你主力语言就是 Go',
      state: 'saved',
      isNew: true,
      summary: ['直播后端', 'Go', '上海'],
      matched: ['Go'],
      missing: [],
      requirements: req(['2027 届本科及以上学历；', '熟悉 Go。']),
      applyUrl: 'https://jobs.bilibili.com/campus',
      sources: [
        { name: 'jobs.bilibili.com', url: 'https://jobs.bilibili.com/', checkedHoursAgo: 4 },
      ],
    },
  ]
}

const extraTracked: FeedJob[] = [
  {
    id: 'alibaba-backend',
    company: '阿里巴巴',
    title: '后端开发工程师',
    cities: ['杭州'],
    jobType: 'fulltime',
    gradYear: 2027,
    degree: '本科及以上',
    deadline: null,
    score: 83,
    reason: '',
    state: 'interview',
    isNew: false,
    summary: [],
    matched: [],
    missing: [],
    requirements: '',
    applyUrl: 'https://talent.alibaba.com/',
    sources: [],
    note: `一面 · ${shortDate(inDays(5))} 14:00`,
  },
  {
    id: 'jd-backend',
    company: '京东',
    title: '后端开发工程师',
    cities: ['北京'],
    jobType: 'fulltime',
    gradYear: 2027,
    degree: '本科及以上',
    deadline: null,
    score: 70,
    reason: '',
    state: 'rejected',
    isNew: false,
    summary: [],
    matched: [],
    missing: [],
    requirements: '',
    applyUrl: 'https://campus.jd.com/',
    sources: [],
    note: '12-10',
  },
]

const sampleMemories: MemoryItem[] = [
  { id: 'm1', type: 'hard_rule', text: '只看上海、杭州的岗位', source: 'user', confirmed: true },
  { id: 'm2', type: 'hard_rule', text: '不要外包公司', source: 'user', confirmed: true },
  { id: 'm3', type: 'soft_pref', text: '偏好金融科技和基础架构方向', source: 'user', confirmed: true },
  { id: 'm4', type: 'soft_pref', text: '大厂优先，但不排斥好的创业公司', source: 'user', confirmed: true },
  { id: 'm5', type: 'instruction', text: '推荐理由写短一点，一句话就行', source: 'user', confirmed: true },
  { id: 'm6', type: 'fact', text: '浙江大学 · 计算机 · 硕士 · 2027 届', source: 'resume', confirmed: true },
  { id: 'm7', type: 'fact', text: '主力语言 Go，熟悉 Redis 和分布式缓存', source: 'resume', confirmed: true },
  {
    id: 'm8',
    type: 'learned',
    text: '这周你隐藏了 6 个销售岗位。以后不再给你推荐销售类岗位？',
    source: 'inferred',
    confirmed: false,
  },
]

/* ---------- hooks used by the screens ---------- */

export interface Feed {
  jobs: FeedJob[]
  /** Jobs added since the last visit. */
  newCount: number
  /** Total open jobs that pass the user's rules. */
  total: number
}

const empty: Feed = { jobs: [], newCount: 0, total: 0 }
let cachedFeed: Feed | null = null

/** Ranked feed (GET /feed). */
export function useFeed(): Feed {
  if (!SAMPLE) return empty
  cachedFeed ??= (() => {
    const jobs = sampleJobs()
    return { jobs, newCount: 12, total: 611 }
  })()
  return cachedFeed
}

export const TRACKER_COLUMNS: JobState[] = [
  'saved',
  'applied',
  'test',
  'interview',
  'offer',
  'rejected',
]

/** Jobs the user is following, for the tracker (user_jobs with a tracker state). */
export function useTracked(): FeedJob[] {
  const { jobs } = useFeed()
  if (!SAMPLE) return []
  return [...jobs, ...extraTracked].filter((j) => TRACKER_COLUMNS.includes(j.state))
}

/** Memories (GET /memories). */
export function useMemories(): MemoryItem[] {
  return SAMPLE ? sampleMemories : []
}
