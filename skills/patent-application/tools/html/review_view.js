(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const data = JSON.parse($('data').textContent);
  const {claims, issues, checks, notes, images, external, design} = data;
  const product = external ? '独立审稿' : '申请稿核对工作台';
  const statuses = {
    explicit: '明确披露', inherent: '可直接推导', needs_confirmation: '待确认',
    unsupported: '无支持', unverified: '未核实'
  };
  const levels = external ? {error: '高影响', warning: '中影响', low: '低影响', info: '提示'}
    : {error: '必须修正', warning: '待复核', info: '提示'};
  const priority = ['error', 'warning', 'low', 'info'];
  issues.sort((a, b) => priority.indexOf(a.level) - priority.indexOf(b.level));
  const features = claims.flatMap(c => c.features);
  const groups = claims.filter(c => c.combination);
  const byId = id => claims.find(c => c.id === id);
  let tab = 'home', current = claims[0], selected = current?.features[0], focusIssue;
  let filter = '', owner = '';

  // 所有案情、摘录、定位均以文本节点呈现。
  function el(tag, cls, ...children) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    node.append(...children.flat().filter(v => v !== null && v !== undefined && v !== false));
    return node;
  }
  const div = (cls, ...children) => el('div', cls, ...children);
  const sub = text => div('sub', text);
  const heading = (title, right) => div('heading', el('h2', '', title), right);
  const card = (...body) => div('card', ...body);
  const empty = text => div('empty', text);
  const badge = (cls, label) => el('span', `badge ${cls}`, label);
  const status = f => badge(f.status, statuses[f.status] || '未核实');
  function button(content, fn, cls = 'link', active = null) {
    const b = el('button', cls, content);
    b.onclick = fn;
    if (active !== null) b.setAttribute('aria-pressed', active);
    return b;
  }
  const link = (label, name, value = '') => button(label, () => go(name, value));
  const field = (label, text) => text && div('field', el('b', '', label), div('value', text));
  const quote = text => text && el('blockquote', '', text);
  function go(name, value = '') {
    tab = name;
    filter = value;
    owner = '';
    $('q').value = '';
    if (tab === 'trace' && value) chooseFirst();
    render();
    window.scrollTo(0, 0);
  }
  function locate(c, f, issue) {
    current = c;
    selected = f || c.features[0];
    focusIssue = issue;
    go('trace');
  }
  function jump(issue) {
    const c = byId(issue.claim);
    if (!c) return null;
    return button(`权利要求 ${c.id} →`, () => locate(c, c.features.find(f => f.id === issue.feature), issue));
  }
  function issueDetail(i, showLink = true) {
    return div('detail',
      div('line', badge(i.level, levels[i.level]), el('strong', '', i.title), showLink && jump(i)),
      sub([i.location, i.feature, i.code].filter(Boolean).join(' · ')),
      quote(i.excerpt), field('证据或缺口', i.evidence), field('可能影响', i.impact),
      field('建议动作', i.action), field('确认人', i.confirmer));
  }
  function openIssue(i) {
    focusIssue = i;
    go('issues');
  }
  function issueRow(i) {
    return button([badge(i.level, levels[i.level]), div('grow', el('strong', '', i.title),
      sub([i.location, i.action || i.evidence].filter(Boolean).join(' · '))), '›'], () => openIssue(i), 'issue-row');
  }
  function metric(title, n, hint, target, key = '') {
    return button([sub(title), el('strong', '', n), sub(hint)], () => go(target, key), 'metric');
  }
  function home() {
    const independent = claims.filter(c => !c.parents.length).length;
    const errors = issues.filter(i => i.level === 'error').length;
    const summary = div('metrics');
    if (!design) {
      summary.append(metric('权利要求', claims.length || '—',
        claims.length ? `独权 ${independent} · 从权 ${claims.length - independent}` : '未定位权项', 'trace'));
      if (!external) {
        summary.append(metric('技术特征', features.length || '—', '按本项新增限定统计', 'trace'),
          metric('特征组合', groups.length || '—', '单独复核联合依据', 'groups'));
      }
    }
    if (external || design) {
      summary.append(metric(design ? '视图与说明' : '结构与材料', checks.length || '—', '查看核验范围', 'checks'));
    }
    summary.append(metric(external ? '高影响问题' : '必须修正', errors, '已列出的问题', 'issues', 'error'),
      metric('待办清单', issues.length, '含人工记录与提示', 'issues'));
    const left = div('stack');
    if (!design && !external) {
      const bar = div('bar'), legend = div('legend');
      const pending = claims.flatMap(c => c.features.filter(f => issues.some(i =>
        i.claim === c.id && i.feature === f.id && i.level !== 'info'))).length;
      for (const [key, label] of Object.entries(statuses)) {
        const count = features.filter(f => f.status === key).length;
        if (!count && key === 'unverified') continue;
        if (count) {
          const seg = button('', () => go('trace', key), key);
          seg.style.flexGrow = count;
          seg.title = `${label} ${count}`;
          seg.setAttribute('aria-label', seg.title);
          bar.append(seg);
        }
        const item = button([el('i', key), label, el('b', '', count)], () => go('trace', key), 'key');
        item.disabled = !count;
        legend.append(item);
      }
      left.append(card(heading('技术特征支持情况', link('查看权要溯源 →', 'trace')),
        features.length ? div('', bar, legend, pending > 0 && sub(`其中 ${pending} 个特征另有待复核或必须修正的问题，有出处不等于已通过人工复核。`)) : empty('没有可统计的映射，未核实支持情况。')));
    }
    left.append(card(heading('优先核对', link('全部问题 →', 'issues')),
      issues.length ? issues.slice(0, 5).map(issueRow) : empty('未列出问题，不代表已通过核验。')));
    const right = div('stack', card(heading('本轮核验范围'),
      el('ul', 'notes', notes.map(n => el('li', '', n))), link('查看核验记录 →', 'checks')));
    if (data.delivery?.length) {
      right.prepend(card(heading('本轮 Word 出具情况'), data.delivery.map(d =>
        div('line delivery', d.name, badge(d.level, d.state))), sub('旧版同名文件不计入本轮交付。')));
    }
    if (external) right.append(card(heading('审稿边界'), div('', '仅供复核，不修改来稿。影响等级不是授权、有效性或修改超范围的法律结论。')));
    return div('stack', summary, div('split', left, right));
  }
  function filters(options, key = 'filter') {
    return div('filters', Object.entries(options).map(([k, label]) => button(label, () => {
      if (key === 'owner') owner = k;
      else filter = k;
      if (tab === 'trace') chooseFirst();
      if (tab === 'issues') focusIssue = null;
      render();
    }, 'pill', (key === 'owner' ? owner : filter) === k)));
  }
  function matches(c) {
    if (filter === 'independent') return !c.parents.length;
    if (filter === 'dependent') return !!c.parents.length;
    return !filter || c.features.some(f => f.status === filter);
  }
  function chooseFirst() {
    current = claims.find(matches);
    selected = current?.features.find(f => f.status === filter) || current?.features[0];
    focusIssue = null;
  }
  function parents(c) {
    return c.parents.length ? div('line', sub('直接引用'), c.parents.map(n => byId(n)
      ? button(`权 ${n} ↑`, () => locate(byId(n))) : sub(`权 ${n} 未定位`))) : sub('独立权利要求');
  }
  function evidence(f) {
    return div('stack', div('line', status(f), el('b', '', f.id || '组合依据')),
      f.refs?.length ? f.refs.map(r => div('evidence', el('strong', '', r.source || '未定位来源'),
        sub([r.version, r.location].filter(Boolean).join(' · ')), quote(r.quote || '未定位原文'))) : sub('原文未定位'),
      field('理由', f.reason), field('说明书对应位置（非原始依据）', f.spec));
  }
  // 原生 button 不能跨行断开，会把权项长句切成块；用行内元素保住完整句子。
  function fragment(f) {
    const node = el('span', `fragment ${f.status}`, f.text);
    const pick = () => { selected = f; render(); };
    node.tabIndex = 0;
    node.setAttribute('role', 'button');
    node.setAttribute('aria-pressed', selected === f);
    node.onclick = pick;
    node.onkeydown = e => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();
      pick();
      document.querySelector('.fragment[aria-pressed="true"]')?.focus();
    };
    return node;
  }
  function original(c) {
    const text = div('original');
    if (external) {
      const excerpt = focusIssue?.claim === c.id && focusIssue.excerpt;
      const at = excerpt ? c.text.indexOf(excerpt) : -1;
      if (at === -1) text.append(c.text);
      else text.append(c.text.slice(0, at), el('mark', '', excerpt), c.text.slice(at + excerpt.length));
      return text;
    }
    let pos = 0;
    for (const f of c.features) {
      const start = f.text ? c.text.indexOf(f.text, pos) : -1;
      if (start === -1) continue;
      text.append(c.text.slice(pos, start), fragment(f));
      pos = start + f.text.length;
    }
    text.append(c.text.slice(pos));
    return text;
  }
  function trace() {
    const options = {'': '全部', independent: '独权', dependent: '从权'};
    if (!external) Object.assign(options, statuses);
    const body = div('stack', filters(options));
    const list = claims.filter(matches);
    if (!list.length) {
      body.append(empty(claims.length ? '此筛选下没有权项。' : '未定位可读权项，请复核原稿和提取记录。'));
      return body;
    }
    if (!list.includes(current)) chooseFirst();
    const c = current, related = issues.filter(i => i.claim === c.id);
    if (external && !related.includes(focusIssue)) focusIssue = related[0];
    const rail = card(heading('权利要求', sub(`${list.length} 项`)), list.map(item => button([
      el('b', '', `权 ${item.id}`), sub(item.parents.length ? `↳ ${item.parents.join('、')}` : '独权')
    ], () => { current = item; selected = item.features.find(f => f.status === filter) || item.features[0];
      focusIssue = null; render(); }, 'tree', c === item)));
    const center = card(heading(`权利要求 ${c.id}`, parents(c)), original(c));
    const aside = div('stack');
    if (external) {
      center.append(heading('本项审稿意见'), related.length ? div('stack', related.map(i =>
        button(i.title, () => { focusIssue = i; render(); }, 'pick', i === focusIssue))) : sub('本项没有定位到审稿意见。'));
      aside.append(card(heading('审稿依据'), focusIssue ? issueDetail(focusIssue, false) : sub('未定位依据')));
    } else {
      center.append(heading(c.parents.length ? '本项新增限定' : '技术限定'),
        c.features.length ? div('stack compact', c.features.map(f => button([status(f), div('', f.text || f.id)],
          () => { selected = f; render(); }, 'pick', f === selected))) : sub('本项未映射技术特征。'));
      if (c.combination) center.append(link('单独核对组合依据 →', 'groups', String(c.id)));
      aside.append(card(heading('原文依据'), selected ? evidence(selected) : sub('未定位')));
      if (related.length) aside.append(card(heading('本项待办'), related.map(issueRow)));
    }
    body.append(div('triple', rail, center, aside));
    return body;
  }
  function combinations() {
    const list = groups.filter(c => !filter || String(c.id) === filter);
    return div('stack', filter && link('← 全部组合', 'groups'),
      list.length ? list.map(c => card(heading(`权利要求 ${c.id}`, button('查看权项 →', () => locate(c))),
        parents(c), div('line', c.features.map(f => button(f.id, () => locate(c, f), 'pill'))),
        quote(c.combination.text || c.text), evidence(c.combination),
        issues.filter(i => i.claim === c.id && /组合|COMBIN/.test(i.title + i.code)).map(issueRow)))
        : empty('没有可展示的组合记录，单项有出处不代表组合成立。'));
  }
  function records() {
    const gallery = images.map(item => {
      const img = el('img');
      img.src = item.src;
      img.alt = item.label;
      return button([img, item.label], () => {
        const viewer = $('viewer');
        viewer.querySelector('img').src = item.src;
        viewer.querySelector('p').textContent = item.label;
        viewer.showModal();
      }, 'figure');
    });
    return div('stack', gallery.length > 0 && card(heading('随页附图', sub('点击放大')), div('gallery', gallery)),
      card(heading('核验记录'), checks.length ? checks.map(r => div('record',
        div('line', badge(r.level, r.level === 'error' ? '异常' : r.level === 'warning' ? '待复核' : '记录'),
          el('strong', '', r.title), jump(r)), div('value', r.text))) : empty('没有核验记录，不能视作一致。')));
  }
  function tasks() {
    const list = issues.filter(i => (!filter || i.level === filter) && (!owner || (i.confirmer || '').includes(owner)));
    if (!list.includes(focusIssue)) focusIssue = list[0];
    return div('stack', div('line', filters({'': '全部影响', ...levels}),
      filters({'': '所有人', '发明人': '发明人', '代理': '代理师'}, 'owner')),
      list.length ? div('split tasks', card(heading('问题清单', sub(`${list.length} 项`)), list.map(i =>
        button([badge(i.level, levels[i.level]), div('grow', el('strong', '', i.title), sub(i.location))],
          () => { focusIssue = i; render(); }, 'issue-row', focusIssue === i))),
        card(issueDetail(focusIssue))) : empty('没有匹配的问题，不代表核验通过。'));
  }
  function search(q) {
    const hits = [];
    function add(values, label, action) {
      const text = values.filter(Boolean).join(' · ');
      const at = text.toLowerCase().indexOf(q.toLowerCase());
      if (at < 0) return;
      hits.push(button([el('strong', '', label), div('sub', text.slice(Math.max(0, at - 50), at),
        el('mark', '', text.slice(at, at + q.length)), text.slice(at + q.length, at + q.length + 90))], action, 'result'));
    }
    for (const c of claims) {
      add([c.text], `权利要求 ${c.id}`, () => locate(c));
      for (const f of [...c.features, c.combination].filter(Boolean)) {
        add([f.id, f.reason, f.spec, ...(f.refs || []).flatMap(r => [r.source, r.location, r.quote])],
          `权 ${c.id} · ${f.id || '组合'}`, () => f === c.combination ? go('groups', String(c.id)) : locate(c, f));
      }
    }
    for (const i of issues) add([i.title, i.location, i.code, i.excerpt, i.evidence, i.impact, i.action, i.confirmer],
      i.title, () => openIssue(i));
    for (const r of checks) add([r.title, r.text], r.title, () => go('checks'));
    return card(heading(`搜索结果 · ${hits.length}`, link('退出搜索', tab, filter)), hits.length ? hits : empty('未找到匹配内容。'));
  }
  const tabs = {home: ['核对总览', home]};
  if (!design) tabs.trace = [external ? '来稿原文' : '权要溯源', trace];
  if (!design && !external) tabs.groups = ['特征组合', combinations];
  tabs.checks = [design ? '视图与说明' : external ? '结构与材料' : '图文与结构', records];
  tabs.issues = ['待确认与修改', tasks];
  function render() {
    const q = $('q').value.trim();
    $('tabs').replaceChildren(...Object.entries(tabs).map(([name, [label]]) =>
      button(label, () => go(name), 'tab', !q && tab === name)));
    $('main').replaceChildren(q ? search(q) : tabs[tab][1]());
  }
  document.title = `${data.title} · ${product}`;
  $('product').textContent = product;
  $('title').textContent = data.title;
  $('title').title = data.title;
  $('meta').textContent = [data.kind, data.stage, data.version].filter(Boolean).join('  ·  ');
  $('stamp').textContent = `离线快照 · ${data.generated}`;
  // 数字在生成时写入；打开页面不联网，只有点击才会访问仓库。
  if (data.repo?.url) {
    const count = n => !Number.isFinite(n) ? '' : n >= 1000 ? `${(n / 1000).toFixed(1).replace(/\.0$/, '')}k` : String(n);
    const targets = [['', ''], ['/stargazers', count(data.repo.stars)], ['/fork', count(data.repo.forks)]];
    [...$('gh').children].forEach((a, i) => {
      const [path, text] = targets[i];
      a.href = data.repo.url + path;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      if (text) {
        a.querySelector('span').textContent = text;
        a.title += `（生成时 ${text}）`;
      }
    });
    $('gh').hidden = false;
  }
  $('q').oninput = render;
  document.onkeydown = e => {
    if (e.key === '/' && !e.ctrlKey && !e.metaKey && document.activeElement !== $('q') && !$('viewer').open) {
      e.preventDefault();
      $('q').focus();
    }
  };
  const root = document.documentElement;
  root.dataset.theme = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  $('theme').onclick = () => { root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; };
  render();
})();
