import { icon, fillIcons } from './icons.js';
import { openRound } from './round.js';
import { cardFields } from './card.js';
import { openHost, hostRequest } from './host.js';

const regions = [
  {
    id: 'general',
    name: '日常词语',
    place: '雾灯港',
    color: '#78603f',
    tint: '#f4ead8',
    thumb: 'art/scenes/market.webp',
    description: [
      '渡船穿过薄雾，停在一座遗忘了词语的海港。',
      '循着线索，帮岛民把概念讲清，再为它起一个新名字。',
    ],
  },
  {
    id: 'physics',
    name: '物理',
    place: '星潮观测站',
    color: '#51658b',
    tint: '#e9edf9',
    description: [
      '铜制望远镜缓缓转向夜空，窗下的潮水正漫过刻痕。',
      '从眼前的现象出发，找出支配这座岛的物理规律。',
    ],
  },
  {
    id: 'math',
    name: '数学',
    place: '无尽回廊',
    color: '#9b713f',
    tint: '#f8edda',
    description: [
      '阳光掠过拱门，把台阶的影子拼成另一座楼梯。',
      '沿着形状、数量与关系，找出藏在回廊里的概念。',
    ],
  },
  {
    id: 'chemistry',
    name: '化学',
    place: '琉光工坊',
    color: '#8c5b79',
    tint: '#f2e8ef',
    description: [
      '晨光穿过玻璃穹顶，瓶中的晶体投下琥珀色的影子。',
      '分清你看见的现象，再解释物质在微观世界的变化。',
    ],
  },
  {
    id: 'biology',
    name: '生物',
    place: '翡翠温室',
    color: '#4f7548',
    tint: '#e6efde',
    description: [
      '沿着苔石小径，走进蕨叶舒展的海岛温室。',
      '在细胞、个体与生态之间，寻找生命运转的线索。',
    ],
  },
];
const teachers = [
  { id: 'guide', name: '岚舟', title: '引路人', description: '从生活里的一个例子出发，陪你慢慢说清。' },
  { id: 'scholar', name: '观澜', title: '思辨学者', description: '用反例和追问，帮你找到概念的边界。' },
  {
    id: 'maker',
    name: '星野',
    title: '实验匠人',
    description: '把想法放进小实验，用预测检验你的解释。',
  },
];
const credentials = {
  openai: 'OPENAI_API_KEY',
  anthropic: 'ANTHROPIC_API_KEY',
  gemini: 'GEMINI_API_KEY',
  deepseek: 'DEEPSEEK_API_KEY',
  qwen: 'DASHSCOPE_API_KEY',
};
const local = { id: 'local', name: '本地导师', configured: true };
const key = (name) => 'archipelago.v1.' + name;
const $ = (sel) => document.querySelector(sel);
function read(store, name, otherwise) {
  try {
    const value = store.getItem(key(name));
    return value ? JSON.parse(value) : otherwise;
  } catch {
    return otherwise;
  }
}
function write(store, name, value) {
  try {
    store.setItem(key(name), JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}
function remove(store, name) {
  try {
    store.removeItem(key(name));
  } catch {}
}
function make(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function makeButton(className, text, fn) {
  const b = make('button', className, text);
  b.type = 'button';
  b.addEventListener('click', fn);
  return b;
}
function art(url, cls, alt = '') {
  const img = make('img', cls);
  img.src = url;
  img.alt = alt;
  img.decoding = 'async';
  return img;
}
function pickBadge() {
  const el = make('span', 'pick');
  el.setAttribute('aria-hidden', 'true');
  el.append(icon('check'));
  return el;
}
const stored = read(localStorage, 'preferences', {}) || {};
const choice = {
  category: regions.some((r) => r.id === stored.category) ? stored.category : 'general',
  scope: typeof stored.scope === 'string' ? stored.scope : '全部',
  teacher: teachers.some((t) => t.id === stored.teacher) ? stored.teacher : 'guide',
  provider: typeof stored.provider === 'string' ? stored.provider : 'local',
  hostModel: typeof stored.hostModel === 'string' ? stored.hostModel : 'deepseek-flash',
};
// The DeepSeek key lives only in this browser: this tab by default, this device if the player asks.
function modelKey() {
  return read(sessionStorage, 'deepseekKey', '') || read(localStorage, 'deepseekKey', '') || '';
}
function storeKey(value, remember) {
  remove(sessionStorage, 'deepseekKey');
  remove(localStorage, 'deepseekKey');
  if (value) write(remember ? localStorage : sessionStorage, 'deepseekKey', value);
}
let catalog = null,
  running = false,
  fetchingCatalog = false,
  loadError = false,
  page = 'explore',
  atlasLimit = 20,
  timer;
let resume = read(sessionStorage, 'session', null);
function modeHistory() {
  const history = read(localStorage, 'modeHistory', []);
  return Array.isArray(history) ? history : [];
}
const selected = () => regions.find((r) => r.id === choice.category);
const selectedTeacher = () => teachers.find((t) => t.id === choice.teacher);
const scopesFor = (id) => catalog?.categories.find((r) => r.id === id)?.scopes || [];
const saveChoice = () => write(localStorage, 'preferences', choice);
const cards = () => {
  const rows = read(localStorage, 'cards', []);
  return Array.isArray(rows) ? rows.filter((x) => x && typeof x.term === 'string') : [];
};
function toast(message) {
  clearTimeout(timer);
  const el = $('#toast');
  el.textContent = message;
  el.hidden = false;
  timer = setTimeout(() => (el.hidden = true), 3800);
}
async function request(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error('暂时连不上群岛服务，请检查连接后重试。');
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const e = new Error(typeof body.error === 'string' ? body.error : '请求未完成，请重试。');
    e.status = response.status;
    throw e;
  }
  return body;
}
function selectRegion(id, { focus = false } = {}) {
  const changed = choice.category !== id;
  choice.category = id;
  if (changed) choice.scope = '全部';
  saveChoice();
  renderExplore();
  if (focus) $('#domain-grid [aria-pressed=true]')?.focus({ preventScroll: true });
}
function updateHero() {
  const route = selected(),
    image = $('#hero-art');
  $('#hero').dataset.domain = route.id;
  image.src = 'art/' + route.id + '.webp';
  $('#hero-tag').textContent = '群岛航线 · ' + route.name;
  $('#hero-title').textContent = route.place;
  $('#hero-description').replaceChildren(
    route.description[0],
    document.createElement('br'),
    route.description[1],
  );
  const index = String(regions.indexOf(route) + 1).padStart(2, '0');
  $('#route-index').replaceChildren(index, make('span', '', '/'), '05');
}
function renderExplore() {
  updateHero();
  $('#domain-grid').replaceChildren(
    ...regions.map((region) => {
      const active = choice.category === region.id;
      const count = catalog?.categories.find((c) => c.id === region.id)?.count;
      const button = makeButton('domain-card', undefined, () =>
        selectRegion(region.id, { focus: true }),
      );
      button.setAttribute('aria-pressed', String(active));
      button.dataset.category = region.id;
      button.style.setProperty('--accent', region.color);
      button.style.setProperty('--accent-bg', region.tint);
      const picture = art(region.thumb || 'art/' + region.id + '.webp', 'domain-picture');
      const info = make('span', 'domain-info'),
        sym = make('span', 'domain-icon'),
        words = make('span');
      sym.append(icon(region.id));
      words.append(
        make('span', 'domain-name', region.name),
        make('span', 'domain-count', count !== undefined ? count + ' 个概念' : region.place),
      );
      info.append(sym, words);
      button.append(picture, info);
      if (active) button.append(pickBadge());
      return button;
    }),
  );
  const scopes = ['全部', ...scopesFor(choice.category)];
  if (catalog && !scopes.includes(choice.scope)) {
    choice.scope = '全部';
    saveChoice();
  }
  $('#scope-label').textContent = choice.category === 'general' ? '词语范围' : '学段范围';
  $('#scope-choices').replaceChildren(
    ...scopes.map((scope) => {
      const b = makeButton('pill', scope, () => {
        choice.scope = scope;
        saveChoice();
        renderExplore();
        $('#scope-choices [aria-pressed=true]')?.focus({ preventScroll: true });
      });
      b.setAttribute('aria-pressed', String(choice.scope === scope));
      return b;
    }),
  );
  $('#teacher-grid').replaceChildren(
    ...teachers.map((t) => {
      const active = t.id === choice.teacher;
      const b = makeButton('teacher-card', undefined, () => {
        choice.teacher = t.id;
        saveChoice();
        renderExplore();
        $('#teacher-grid [aria-pressed=true]')?.focus({ preventScroll: true });
      });
      b.setAttribute('aria-pressed', String(active));
      const info = make('span', 'teacher-info'),
        head = make('span');
      head.append(make('strong', 'teacher-name', t.name), make('span', 'teacher-role', t.title));
      info.append(head, make('span', 'teacher-desc', t.description));
      b.append(art('art/' + t.id + '.webp', 'teacher-portrait'), info);
      if (active) b.append(pickBadge());
      return b;
    }),
  );
  $('#departure-selection').textContent = [
    selected().name,
    choice.scope === '全部' ? '全部范围' : choice.scope,
    selectedTeacher().name,
  ].join('　·　');
  $('#modes-open').disabled = running || !catalog?.modes?.length;
  $('#resume-panel').hidden = !resume?.id;
  if (resume?.id) $('#resume-label').textContent = '未完成的航行 · ' + (resume.scene || '群岛探索');
}
function showSheet(title, contents) {
  $('#sheet-title').textContent = title;
  $('#sheet-body').replaceChildren(...contents);
  if (!$('#sheet').open) $('#sheet').showModal();
  else {
    $('#sheet-title').tabIndex = -1;
    $('#sheet-title').focus({ preventScroll: true });
    $('#sheet').scrollTop = 0;
  }
}
function guide() {
  const list = make('ol', 'steps');
  const rules = [
    ['compass', '猜词', '导师从一条本质线索开始。猜错了可以再试、要提示，或揭晓后继续。'],
    ['chat', '解释', '岛民的世界里缺少这个概念。用他们熟悉的事物讲清它，再用一个边界案例检验。'],
    ['feather', '命名', '保留你认为最重要的差别，为概念铸一个新名字。名字由你决定。'],
    ['journal', '回望', '回看解释的变化，写下一条可迁移的发现。完成后，概念卡会收入航行手记。'],
  ];
  for (const [symbol, label, description] of rules) {
    const li = make('li'),
      mark = make('span', 'step-icon'),
      body = make('div');
    mark.append(icon(symbol));
    body.append(make('strong', '', label), make('p', '', description));
    li.append(mark, body);
    list.append(li);
  }
  const controls = make('div', 'sheet-actions');
  if (catalog?.modes?.length) controls.append(makeButton('button outline', '打开玩法册', modeBook));
  controls.append(makeButton('button pine', '回到探索', () => $('#sheet').close()));
  showSheet('四幕玩法', [list, controls]);
}
function modeBook() {
  const modes = catalog?.modes || [];
  if (!modes.length) return;
  const groups = [...new Set(modes.map((mode) => mode.group))];
  const tabs = make('div', 'mode-groups');
  tabs.setAttribute('role', 'group');
  tabs.setAttribute('aria-label', '玩法类别');
  const label = make('label', 'mode-select-label', '选择玩法');
  const select = make('select', 'mode-select');
  label.htmlFor = select.id = 'mode-select';
  const description = make('div', 'mode-description');
  description.setAttribute('aria-live', 'polite');
  const controls = make('div', 'sheet-actions');
  const launch = makeButton('button pine', '进入练习', () => start(null, select.value));
  const draw = makeButton('button outline', '抽个没练过的', () => {
    const group = modes.find((mode) => mode.id === select.value).group;
    const history = modeHistory();
    const unplayed = modes.filter((mode) => mode.group === group && !history.includes(mode.id));
    if (!unplayed.length) return;
    select.value = unplayed[Math.floor(Math.random() * unplayed.length)].id;
    describe();
  });
  controls.append(draw, launch);
  function describe() {
    const mode = modes.find((item) => item.id === select.value);
    const history = modeHistory();
    draw.disabled = modes.filter((item) => item.group === mode.group).every((item) => history.includes(item.id));
    draw.title = draw.disabled ? '这一组的玩法都已开始过' : '从本机尚未开始的玩法中抽取';
    const frame = make('dl', 'mode-frame');
    for (const [term, value] of [['练什么', mode.muscle], ['好玩在哪', mode.hook], ['要留下', mode.evidence]]) {
      if (value) frame.append(make('dt', '', term), make('dd', '', value));
    }
    description.replaceChildren(make('h3', '', mode.title), make('p', '', mode.focus), frame,
      make('span', 'meta', (mode.group === '主线练法'
        ? [selected().name, choice.scope, selectedTeacher().name].join(' · ')
        : '玩法自带情境 · ' + selectedTeacher().name) + (mode.steps ? ' · 共 ' + mode.steps + ' 步' : '')));
  }
  function activate(group) {
    [...tabs.children].forEach((tab) => tab.setAttribute('aria-pressed', String(tab.dataset.group === group)));
    populateSelect(select, modes.filter((mode) => mode.group === group).map((mode) => [mode.id, mode.title]));
    describe();
  }
  groups.forEach((group) => {
    const tab = makeButton('pill', group, () => activate(group));
    tab.dataset.group = group;
    tabs.append(tab);
  });
  select.addEventListener('change', describe);
  activate(groups[0]);
  showSheet('玩法册', [tabs, label, select, description, controls]);
}
function keySection() {
  const box = make('div', 'key-field');
  const label = make('label', 'mode-select-label', 'DeepSeek 密钥（让 AI 按技能主持整局）');
  const field = make('input');
  field.type = 'password';
  field.autocomplete = 'off';
  field.spellcheck = false;
  field.placeholder = 'sk-…';
  field.value = modelKey();
  label.htmlFor = field.id = 'deepseek-key';
  const modelLabel = make('label', 'mode-select-label', '模型');
  const model = make('select');
  modelLabel.htmlFor = model.id = 'deepseek-model';
  for (const m of catalog?.hostModels || [{ id: 'deepseek-flash', name: 'DeepSeek Flash' }]) {
    const o = make('option', '', m.name);
    o.value = m.id;
    model.append(o);
  }
  model.value = choice.hostModel;
  const remember = make('label', 'key-remember');
  const check = make('input');
  check.type = 'checkbox';
  check.checked = !!read(localStorage, 'deepseekKey', '');
  remember.append(check, '在这台设备上记住（不勾选则关掉标签页即清除）');
  const privacy = make(
    'p',
    'model-note',
    '密钥只保存在你的浏览器里。每次对话时随请求转交 DeepSeek，服务器不保存、不写日志。不填密钥时，由本地导师按词卡陪练。',
  );
  const actions = make('div', 'sheet-actions');
  actions.append(
    makeButton('button outline', '清除密钥', () => {
      storeKey('', false);
      field.value = '';
      toast('密钥已从这个浏览器清除。');
    }),
    makeButton('button pine', '保存密钥', () => {
      const value = field.value.trim();
      if (value && !/^[A-Za-z0-9._-]{16,200}$/.test(value)) {
        toast('密钥格式看起来不对，请检查。');
        return;
      }
      storeKey(value, check.checked);
      choice.hostModel = model.value;
      saveChoice();
      toast(value ? '已保存。下一次探索将由 AI 主持。' : '未填写密钥，将使用本地导师。');
    }),
  );
  box.append(label, field, modelLabel, model, remember, privacy, actions);
  return box;
}
function settings() {
  const note = make('p', '', '选择随行导师使用的对话模型。本地导师可直接使用。');
  const form = make('form');
  const providers = catalog?.providers || [local];
  let pending = choice.provider;
  for (const provider of providers) {
    const row = make('label', 'provider-row'),
      radio = make('input');
    radio.type = 'radio';
    radio.name = 'model';
    radio.value = provider.id;
    radio.checked = provider.id === pending;
    radio.disabled = !provider.configured;
    radio.addEventListener('change', () => (pending = radio.value));
    const item = make('span', 'provider-item');
    item.append(make('strong', '', provider.name));
    item.append(
      make(
        'p',
        '',
        provider.id === 'local' ? '词卡线索、边界练习与自评' : credentials[provider.id] || '服务端配置',
      ),
    );
    row.append(
      radio,
      item,
      make(
        'span',
        'provider-status' + (provider.configured ? ' ready' : ''),
        provider.configured ? '可用' : '待配置',
      ),
    );
    form.append(row);
  }
  const tip = make(
    'p',
    'model-note',
    '在线模型从服务端读取 API 密钥。管理员可在环境设置中为对应服务配置上方变量。',
  );
  const controls = make('div', 'sheet-actions');
  controls.append(
    makeButton('button pine', '保存选择', () => {
      choice.provider = pending;
      saveChoice();
      $('#sheet').close();
      toast('模型选择已保存，将用于下一次探索。');
    }),
  );
  const legacy = make('details');
  legacy.append(make('summary', '', '按词卡分步练习时使用的模型（服务端配置）'), note, form, tip, controls);
  showSheet('模型设置', [keySection(), legacy]);
}
function addCard(card, session) {
  if (!card || !session?.id) return;
  const old = cards(),
    entry = {
      ...card,
      sessionId: session.id,
      conceptId: session.concept?.id,
      teacher: session.teacher,
      category: session.category,
      scope: session.scope,
      scene: session.scene,
      visual: session.visual,
      created: Date.now(),
    };
  if (old.some((c) => c.sessionId === session.id)) return;
  if (!write(localStorage, 'cards', [entry, ...old])) toast('这台设备的存储空间不足，手记未保存。');
  if (page === 'journal') renderJournal();
}
function present(session) {
  if (session.stage !== 'done') {
    resume = { id: session.id, scene: session.mode?.title || session.scene };
    write(sessionStorage, 'session', resume);
  }
  renderExplore();
  openRound(session, {
    onCard: (card, latest) => addCard(card, latest || session),
    onClose: (latest) => {
      const current = latest || session;
      if (current.stage === 'done') {
        if (current.card) addCard(current.card, current);
        resume = null;
        remove(sessionStorage, 'session');
      } else {
        resume = { id: current.id, scene: current.mode?.title || current.scene };
        write(sessionStorage, 'session', resume);
      }
      renderExplore();
      if (page === 'journal') renderJournal();
    },
  });
}
function setBusy(busy) {
  running = busy;
  $('#modes-open').disabled = busy || !catalog?.modes?.length;
  for (const sel of ['#start-round', '#start-bottom', '#resume']) $(sel).disabled = busy;
  if (busy) $('#start-round span').textContent = '准备航线…';
  else $('#start-round span').textContent = '开始探索';
}
function addHostCard(card, session) {
  addCard(
    { ...card, mode: card.mode ? { title: card.mode } : undefined },
    {
      ...session,
      concept: session.conceptId ? { id: session.conceptId } : undefined,
      scene: session.modeTitle || regions.find((r) => r.id === session.category)?.place,
    },
  );
}
function presentHost(session, label) {
  const scene = label || session.modeTitle || regions.find((r) => r.id === session.category)?.place || '失语群岛';
  resume = { id: session.id, scene, kind: 'host' };
  write(sessionStorage, 'session', resume);
  renderExplore();
  openHost(session, {
    title: scene,
    getKey: modelKey,
    onCard: addHostCard,
    onClose: (latest) => {
      if (latest.act === 'done') {
        resume = null;
        remove(sessionStorage, 'session');
      }
      renderExplore();
      if (page === 'journal') renderJournal();
    },
  });
}
async function startHost(concept, mode) {
  setBusy(true);
  $('#start-round span').textContent = '主持人备局…';
  const payload = {
    category: concept?.category || choice.category,
    scope: concept?.scope || choice.scope,
    teacher: choice.teacher,
    model: choice.hostModel,
  };
  if (mode) payload.mode = mode;
  if (concept) payload.conceptId = concept.id;
  try {
    const session = await hostRequest('api/host/sessions', modelKey(), payload);
    if ($('#sheet').open) $('#sheet').close();
    presentHost(session, concept?.scene);
  } catch (err) {
    toast(err.message);
  } finally {
    setBusy(false);
  }
}
async function start(concept, mode) {
  if (running) return;
  if (modelKey()) return startHost(concept, mode);
  setBusy(true);
  const { hostModel, ...payload } = choice;
  if (mode) payload.mode = mode;
  if (concept) {
    payload.category = concept.category;
    payload.scope = concept.scope;
    payload.conceptId = concept.id;
  }
  try {
    const session = await request('api/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (mode) {
      const history = modeHistory();
      write(localStorage, 'modeHistory', [...new Set([...history, mode])]);
    }
    if ($('#sheet').open) $('#sheet').close();
    present(session);
    if (!read(sessionStorage, 'localNoticeShown', false)) {
      write(sessionStorage, 'localNoticeShown', true);
      toast('本局由本地导师按词卡陪练。想让 AI 按技能灵活主持，请在「模型设置」填入 DeepSeek 密钥。');
    }
  } catch (err) {
    if ($('#sheet').open) {
      let message = $('#sheet-body [role="alert"]');
      if (!message) {
        message = make('p', 'issue');
        message.setAttribute('role', 'alert');
        $('#sheet-body').append(message);
      }
      message.textContent = err.message;
    } else toast(err.message);
  } finally {
    setBusy(false);
  }
}
async function continueRound() {
  if (running || !resume) return;
  setBusy(true);
  try {
    if (resume.kind === 'host') presentHost(await hostRequest('api/host/sessions/' + encodeURIComponent(resume.id)), resume.scene);
    else present(await request('api/sessions/' + encodeURIComponent(resume.id)));
  } catch (err) {
    if (err.status === 404 || err.status === 410) {
      resume = null;
      remove(sessionStorage, 'session');
      renderExplore();
      toast('上次航行已结束，可以开始新一局。');
    } else toast(err.message);
  } finally {
    setBusy(false);
  }
}
function populateSelect(node, options) {
  const previous = node.value;
  node.replaceChildren(
    ...options.map(([value, label]) => {
      const el = make('option', '', label);
      el.value = value;
      return el;
    }),
  );
  if (options.some(([id]) => id === previous)) node.value = previous;
}
function setupAtlas() {
  populateSelect($('#atlas-domain'), [['', '全部领域'], ...regions.map((r) => [r.id, r.name])]);
  const domain = $('#atlas-domain').value;
  const scopes = domain
    ? scopesFor(domain)
    : [...new Set((catalog?.categories || []).flatMap((c) => c.scopes))];
  populateSelect($('#atlas-scope'), [['', '全部范围'], ...scopes.map((s) => [s, s])]);
  renderAtlas();
}
function sceneCover(concept) {
  const img = art(concept.visual?.backdrop || 'art/' + concept.category + '.webp', '');
  img.loading = 'lazy';
  const v = Number(concept.visual?.variation || 0);
  img.style.objectPosition = 35 + (v % 30) + '% ' + (38 + (v % 25)) + '%';
  return img;
}
function practiceSheet(concept) {
  const image = sceneCover(concept);
  image.className = 'sheet-cover';
  const text = make('p', '', concept.scene + '的居民正等着你。你已经知道词名，本次将从解释幕开始。');
  const meta = make(
    'div',
    'meta',
    [regions.find((r) => r.id === concept.category)?.name, concept.scope, selectedTeacher().name].join(
      '　·　',
    ),
  );
  const action = make('div', 'sheet-actions');
  action.append(makeButton('button pine', '进入场景', () => start(concept)));
  showSheet(concept.term, [image, meta, text, action]);
}
function empty(content, btn, fn) {
  const el = make('div', 'empty-state');
  el.append(icon('book-open'), make('p', '', content));
  if (btn) el.append(makeButton('button outline', btn, fn));
  return el;
}
function renderAtlas() {
  const query = $('#atlas-query').value.trim().toLocaleLowerCase();
  const category = $('#atlas-domain').value,
    scope = $('#atlas-scope').value;
  const rows = (catalog?.concepts || []).filter(
    (c) =>
      (!category || c.category === category) &&
      (!scope || c.scope === scope) &&
      (!query || (c.term + ' ' + c.scene).toLocaleLowerCase().includes(query)),
  );
  $('#atlas-count').textContent = catalog
    ? '共 ' + rows.length + ' 张词卡'
    : loadError
      ? '词库暂不可用'
      : '正在读取词库…';
  const container = $('#atlas-results');
  container.replaceChildren();
  for (const concept of rows.slice(0, atlasLimit)) {
    const b = makeButton('concept-card', undefined, () => practiceSheet(concept));
    const info = make('span', 'concept-info'),
      caption = make('span', 'scene-caption');
    caption.append(icon('pin'), concept.scene);
    info.append(
      make('span', 'meta', regions.find((r) => r.id === concept.category)?.name + ' · ' + concept.scope),
      make('strong', '', concept.term),
      caption,
    );
    b.append(sceneCover(concept), info);
    container.append(b);
  }
  $('#atlas-more').replaceChildren();
  if (catalog && !rows.length)
    container.append(
      empty('当前范围没有匹配的词条。', '清空筛选', () => {
        $('#atlas-query').value = '';
        $('#atlas-domain').value = '';
        $('#atlas-scope').value = '';
        setupAtlas();
      }),
    );
  if (rows.length > atlasLimit)
    $('#atlas-more').append(
      makeButton('button outline', '查看更多词条', () => {
        atlasLimit += 20;
        renderAtlas();
      }),
    );
  if (loadError && !catalog) container.append(empty('未能读取词库。', '重新连接', loadCatalog));
}
function reviewCard(card, recall = '') {
  const contents = [];
  for (const [name, value] of [['这次回炉', recall], ['我起的新名', card.name], ...cardFields(card)]) {
    if (!value) continue;
    const line = make('div', 'review-line');
    line.append(make('strong', '', name), make('p', '', String(value)));
    contents.push(line);
  }
  const target = catalog?.concepts.find((c) => c.id === card.conceptId);
  const mode = catalog?.modes?.find((item) => item.id === (card.mode?.id || card.mode));
  if (mode || target) {
    const controls = make('div', 'sheet-actions');
    controls.append(makeButton('button pine', '再练一次', () => mode ? start(null, mode.id) : start(target)));
    contents.push(controls);
  }
  showSheet(card.term + (card.partial ? ' · 未完手记' : ' · 本质卡'), contents);
}
function recallCard(card) {
  const field = make('textarea', 'round-input');
  const label = make('label', 'mode-select-label', '换一个今天遇到的例子，你会怎样向新居民讲清这个关系？');
  label.htmlFor = field.id = 'recall-answer';
  field.rows = 3;
  const compare = makeButton('button pine', '对照原卡', () => reviewCard(card, field.value.trim()));
  compare.disabled = true;
  field.addEventListener('input', () => { compare.disabled = !field.value.trim(); });
  const controls = make('div', 'sheet-actions');
  controls.append(compare);
  showSheet('回炉 · ' + (card.name || card.term), [label, field, controls]);
}
function renderJournal() {
  const content = $('#journal-content'),
    saved = cards();
  content.replaceChildren();
  if (!saved.length) {
    content.append(
      empty(
        '手记里还没有本质卡。完成一次回望，就能留下第一张。',
        '前往探索大厅',
        () => (location.hash = 'explore'),
      ),
    );
    return;
  }
  const grid = make('div', 'journal-grid');
  for (const card of saved) {
    const b = makeButton('journal-card', undefined, () => reviewCard(card));
    const info = make('span', 'concept-info');
    info.append(
      make(
        'span',
        'meta',
        new Date(card.created).toLocaleDateString('zh-CN') + ' · ' + (card.mode?.title || (card.mode ? '专项练习' : card.scene) || '失语群岛'),
      ),
      make('strong', '', card.name || card.term),
      make('span', 'scene-caption', [card.term, card.partial ? '未完手记' : ''].filter(Boolean).join(' · ')),
    );
    b.append(sceneCover(card), info);
    const entry = make('div', 'journal-entry');
    entry.append(b, makeButton('text-link recall-link', '回炉练习', () => recallCard(card)));
    grid.append(entry);
  }
  content.append(grid);
}
function route() {
  const hash = location.hash.slice(1);
  page = ['atlas', 'journal'].includes(hash) ? hash : 'explore';
  for (const view of ['explore', 'atlas', 'journal']) {
    $('#' + view + '-page').hidden = view !== page;
    const link = $('.topnav [data-page="' + view + '"]');
    if (view === page) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  document.title = { explore: '探索大厅', atlas: '概念图鉴', journal: '航行手记' }[page] + ' · 失语群岛';
  if (page === 'atlas') setupAtlas();
  if (page === 'journal') renderJournal();
}
async function loadCatalog() {
  if (fetchingCatalog) return;
  fetchingCatalog = true;
  try {
    catalog = await request('api/catalog');
    if (!catalog.providers.some((p) => p.id === choice.provider && p.configured))
      choice.provider = 'local';
    loadError = false;
    $('#connection-issue').hidden = true;
    saveChoice();
    renderExplore();
    if (page === 'atlas') setupAtlas();
  } catch (err) {
    loadError = true;
    const box = $('#connection-issue');
    box.hidden = false;
    box.replaceChildren('未能读取词库。', makeButton('', '重新连接', loadCatalog));
    if (page === 'atlas') renderAtlas();
  } finally {
    fetchingCatalog = false;
  }
}
fillIcons();
renderExplore();
route();
loadCatalog();
$('#route-prev').addEventListener('click', () =>
  selectRegion(regions[(regions.indexOf(selected()) + 4) % 5].id),
);
$('#route-next').addEventListener('click', () =>
  selectRegion(regions[(regions.indexOf(selected()) + 1) % 5].id),
);
for (const id of ['#guide-open', '#footer-guide']) $(id).addEventListener('click', guide);
$('#settings-open').addEventListener('click', settings);
$('#sheet-close').addEventListener('click', () => $('#sheet').close());
$('#sheet').addEventListener('click', (e) => {
  if (e.target === $('#sheet')) {
    const r = e.target.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
      e.target.close();
  }
});
for (const id of ['#start-round', '#start-bottom']) $(id).addEventListener('click', () => start());
$('#modes-open').addEventListener('click', modeBook);
$('#resume').addEventListener('click', continueRound);
$('#atlas-domain').addEventListener('change', () => {
  $('#atlas-scope').value = '';
  atlasLimit = 20;
  setupAtlas();
});
$('#atlas-scope').addEventListener('change', () => {
  atlasLimit = 20;
  renderAtlas();
});
$('#atlas-query').addEventListener('input', () => {
  atlasLimit = 20;
  renderAtlas();
});
window.addEventListener('hashchange', () => {
  route();
  window.scrollTo({ top: 0, behavior: 'instant' });
});
