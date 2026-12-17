// 预览外壳：根据 #hash 渲染对应页面，并在右下角放一个切换页面的小工具栏（截图时用 ?shot 隐藏）。
(() => {
  const shot = new URLSearchParams(location.search).has('shot')
  const app = document.getElementById('app')
  function draw() {
    const key = (location.hash || '#today').slice(1)
    app.innerHTML = window.render(key)
    app.dataset.screen = key
    document.querySelectorAll('.jg-switch a').forEach((a) => a.classList.toggle('on', a.hash === '#' + key))
    window.afterRender && window.afterRender(key)
  }
  document.addEventListener('click', (e) => {
    const go = e.target.closest('[data-go]')
    if (go) { e.preventDefault(); location.hash = go.dataset.go }
  })
  window.addEventListener('hashchange', draw)
  if (!shot) {
    const bar = document.createElement('nav')
    bar.className = 'jg-switch'
    bar.innerHTML = `<a href="../index.html" class="home">← 全部方案</a>` +
      JG.screens.concat(window.extraScreens || []).map((s) => `<a href="#${s.key}">${s.label}</a>`).join('')
    document.body.appendChild(bar)
    const st = document.createElement('style')
    st.textContent = `.jg-switch{position:fixed;right:16px;bottom:16px;z-index:9999;display:flex;gap:2px;padding:4px;border-radius:999px;background:rgba(20,20,24,.86);backdrop-filter:blur(10px);font:12px/1 system-ui,'Microsoft YaHei UI',sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.25)}
.jg-switch a{color:#cfd2da;text-decoration:none;padding:7px 11px;border-radius:999px}.jg-switch a:hover{color:#fff;background:rgba(255,255,255,.08)}.jg-switch a.on{background:#fff;color:#111}.jg-switch .home{color:#8e93a0}`
    document.head.appendChild(st)
  }
  draw()
})()
