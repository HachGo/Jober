// 设计稿共用的示例数据。公司和岗位名只为演示版式，数字不是真实数据。
// Mock data shared by every design direction. Not real postings.
window.JG = (() => {
  const user = { name: '小林', school: '浙江大学', major: '计算机科学', degree: '硕士', grad: '2027届', phoneTail: '8812' }
  const today = { date: '12月17日', weekday: '周四', full: '2026年12月17日 周四', greeting: '晚上好', newCount: 12, ddlWeek: 3 }
  const stats = { jobs: 611, companies: 122, sources: 20 } // 来自 marketing/brand.json（2026-12-11）

  const jobs = [
    { id: 1, company: '腾讯', mark: '腾', hue: 205, title: '后台开发工程师', team: '微信支付', cities: ['上海', '深圳'], type: '校招', grad: '2027届', degree: '硕士及以上', ddl: '12-20', days: 3, match: 92, isNew: true, sources: 3, checked: '2 小时前',
      reason: '你的 Go + Redis 分布式缓存项目，正好对上他们缓存组的要求', hits: ['Go', 'Redis', '分布式缓存'], miss: ['Kafka'],
      summary: ['微信支付后台，Go 或 C++', '看重分布式系统经验', '上海、深圳都可以，硕士优先'] },
    { id: 2, company: '蚂蚁集团', mark: '蚂', hue: 250, title: '服务端研发工程师', team: '支付宝技术部', cities: ['杭州'], type: '校招', grad: '2027届', degree: '本科及以上', ddl: '12-18', days: 1, match: 87, isNew: true, sources: 2, checked: '1 小时前',
      reason: '要求 Java/Go 二选一，你有一段支付相关实习', hits: ['Go', 'MySQL', '支付实习'], miss: ['Java'],
      summary: ['支付宝核心链路服务端', 'Java 为主，接受 Go', '杭州'] },
    { id: 3, company: '字节跳动', mark: '字', hue: 185, title: '后端开发工程师 - 抖音电商', team: '抖音电商', cities: ['上海', '杭州'], type: '校招', grad: '2027届', degree: '本科及以上', ddl: '12-18', days: 1, match: 84, isNew: false, sources: 4, checked: '30 分钟前',
      reason: '高并发方向，和你的缓存项目相关', hits: ['Go', '高并发'], miss: ['K8s'],
      summary: ['电商交易系统', 'Go 优先', '上海或杭州'] },
    { id: 4, company: '招商银行', mark: '招', hue: 0, title: '金融科技岗（软件开发）', team: '总行信息技术部', cities: ['杭州'], type: '校招', grad: '2027届', degree: '硕士及以上', ddl: '12-20', days: 3, match: 78, isNew: true, sources: 2, checked: '5 小时前',
      reason: '你说过偏好金融科技，这个岗位在杭州', hits: ['金融科技偏好', '杭州'], miss: ['Java'],
      summary: ['银行核心系统开发', '稳定、有培训', '杭州分行'] },
    { id: 5, company: '美团', mark: '美', hue: 45, title: '后端开发工程师（到店）', team: '到店事业群', cities: ['上海'], type: '校招', grad: '2027届', degree: '本科及以上', ddl: '12-26', days: 9, match: 81, isNew: false, sources: 3, checked: '3 小时前',
      reason: '你在美团实习过，团队技术栈相近', hits: ['美团实习', 'Go'], miss: [],
      summary: ['到店交易后端', 'Java/Go', '上海'] },
    { id: 6, company: '小红书', mark: '小', hue: 355, title: '后端研发工程师 - 社区', team: '社区技术', cities: ['上海'], type: '校招', grad: '2027届', degree: '本科及以上', ddl: '12-31', days: 14, match: 76, isNew: true, sources: 1, checked: '6 小时前',
      reason: '社区推荐后端，用到 Redis 和消息队列', hits: ['Redis'], miss: ['Kafka', 'Flink'],
      summary: ['社区内容后端', 'Go/Java', '上海'] },
    { id: 7, company: '网易', mark: '网', hue: 20, title: '游戏服务端开发', team: '雷火事业群', cities: ['杭州'], type: '实习', grad: '2027届', degree: '本科及以上', ddl: '01-05', days: 19, match: 68, isNew: false, sources: 2, checked: '8 小时前',
      reason: '服务端方向，但偏 C++，和你经历有差距', hits: ['服务端'], miss: ['C++', '游戏'],
      summary: ['游戏服务端', 'C++ 为主', '杭州'] },
    { id: 8, company: '哔哩哔哩', mark: 'B', hue: 330, title: 'Go 开发工程师', team: '直播技术部', cities: ['上海'], type: '校招', grad: '2027届', degree: '本科及以上', ddl: '01-10', days: 24, match: 89, isNew: true, sources: 2, checked: '1 小时前',
      reason: '明确要 Go，你主力语言就是 Go', hits: ['Go', 'Redis', '微服务'], miss: [],
      summary: ['直播后端', 'Go 为主', '上海'] },
  ]

  const deadlines = [jobs[1], jobs[2], jobs[0], jobs[3]]

  const noticed = { text: '这周你隐藏了 6 个销售岗位。以后不再给你推销售类岗位？', yes: '好，不再推', no: '先不用' }

  const tracker = [
    { key: 'saved', name: '已收藏', items: [ { c: '腾讯', t: '后台开发', meta: '截止 12-20', hue: 205 }, { c: '小红书', t: '后端研发', meta: '截止 12-31', hue: 355 }, { c: '哔哩哔哩', t: 'Go 开发', meta: '截止 01-10', hue: 330 } ] },
    { key: 'applied', name: '已投递', items: [ { c: '字节跳动', t: '后端开发', meta: '12-02 投递', hue: 185 }, { c: '美团', t: '后端开发', meta: '12-05 投递', hue: 45 } ] },
    { key: 'test', name: '笔试', items: [ { c: '美团', t: '笔试', meta: '12-19 19:00', hue: 45, alert: true } ] },
    { key: 'interview', name: '面试', items: [ { c: '阿里巴巴', t: '一面', meta: '12-22 14:00', hue: 25 } ] },
    { key: 'offer', name: 'Offer', items: [] },
    { key: 'rejected', name: '未通过', items: [ { c: '京东', t: '后端开发', meta: '12-10', hue: 0 } ] },
  ]

  const memory = {
    rules: [ { text: '只看上海、杭州的岗位', src: '你说的 · 12-10' }, { text: '不要外包公司', src: '你说的 · 12-10' } ],
    prefs: [ { text: '偏好大厂和金融科技', src: '你说的' }, { text: '比起 Java 更喜欢 Go', src: '学到的 · 你确认过' } ],
    instr: [ { text: '每天早上 8:00 发简报', src: '你说的' }, { text: '简历语气保持谦虚', src: '你说的' } ],
    facts: [ { text: '硕士 · 浙江大学 · 2027届', src: '来自简历' } ],
    pending: [ { text: '以后不再推销售类岗位？', src: '学到的' } ],
  }

  const nav = [
    { key: 'today', label: '今日', icon: 'sun' },
    { key: 'jobs', label: '岗位', icon: 'briefcase' },
    { key: 'tracker', label: '投递进度', icon: 'kanban' },
    { key: 'resume', label: '简历', icon: 'file' },
    { key: 'memory', label: '记忆', icon: 'book' },
    { key: 'sources', label: '信息源', icon: 'plus' },
  ]

  const screens = [
    { key: 'today', label: '今日' }, { key: 'jobs', label: '岗位' }, { key: 'detail', label: '岗位详情' },
    { key: 'tracker', label: '投递进度' }, { key: 'memory', label: '记忆' }, { key: 'login', label: '登录' },
  ]

  const ddlLevel = (d) => (d <= 1 ? 'danger' : d <= 3 ? 'warn' : 'muted')
  const ddlText = (d) => (d <= 0 ? '今天截止' : d === 1 ? '明天截止' : `${d} 天后截止`)
  const matchLevel = (m) => (m >= 85 ? 'high' : m >= 70 ? 'mid' : 'low')

  const P = {
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2m-7.07-17.07 1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
    briefcase: '<path d="M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/><rect x="2" y="6" width="20" height="14" rx="2"/>',
    kanban: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 7v7M12 7v4M16 7v9"/>',
    file: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4M10 9H8m8 4H8m8 4H8"/>',
    book: '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    plus: '<circle cx="12" cy="12" r="10"/><path d="M8 12h8M12 8v8"/>',
    settings: '<path d="M21 4h-7M10 4H3m18 8h-9m-4 0H3m18 8h-5m-4 0H3M14 2v4M8 10v4m8 4v4"/>',
    search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    star: '<path d="M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z"/>',
    bookmark: '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    ext: '<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    pin: '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3M12 9v4m0 4h.01"/>',
    arrow: '<path d="M5 12h14m-7-7 7 7-7 7"/>',
    back: '<path d="M19 12H5m7 7-7-7 7-7"/>',
    ban: '<circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/>',
    heart: '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
    bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9m4.3 13a1.94 1.94 0 0 0 3.4 0"/>',
    sparkles: '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>',
    cal: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    zap: '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>',
    user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    cap: '<path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0zM22 10v6M6 12.5V16a6 3 0 0 0 12 0v-3.5"/>',
    min: '<path d="M5 12h14"/>', max: '<rect x="5" y="5" width="14" height="14" rx="1"/>',
    send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    filter: '<path d="M22 3H2l8 9.46V19l4 2v-8.54z"/>',
    eye: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',
    more: '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
    chevron: '<path d="m9 18 6-6-6-6"/>', down: '<path d="m6 9 6 6 6-6"/>',
    flame: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    trash: '<path d="M3 6h18m-2 0v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6m3 0V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
    edit: '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/>',
  }
  const icon = (n, s = 18, w = 1.75) =>
    `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || ''}</svg>`

  return { user, today, stats, jobs, deadlines, noticed, tracker, memory, nav, screens, ddlLevel, ddlText, matchLevel, icon }
})()
