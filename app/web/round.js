import { icon } from './icons.js';
import { cardFields } from './card.js';
import { experimentFor } from './experiments.js';

const acts = [
  {
    id: 'guess',
    name: '猜词',
    number: '第一幕',
    symbol: 'compass',
    prompt: '你猜是什么？',
    placeholder: '写下你想到的词…',
  },
  {
    id: 'explain',
    name: '解释',
    number: '第二幕',
    symbol: 'chat',
    prompt: '你会怎样向岛民解释？',
    placeholder: '从岛民熟悉的事物说起…',
  },
  {
    id: 'name',
    name: '命名',
    number: '第三幕',
    symbol: 'feather',
    prompt: '你想给它起什么名字？',
    placeholder: '写下你铸的新名字或命名理由…',
  },
  {
    id: 'reflect',
    name: '回望',
    number: '第四幕',
    symbol: 'journal',
    prompt: '回望这一程，你发现了什么？',
    placeholder: '写下你的发现…',
  },
];

const teachers = {
  guide: { name: '岚舟', title: '引路人' },
  scholar: { name: '观澜', title: '思辨学者' },
  maker: { name: '星野', title: '实验匠人' },
};
const domains = {
  general: '日常词语',
  physics: '物理',
  math: '数学',
  chemistry: '化学',
  biology: '生物',
};
const services = {
  local: '本地导师',
  openai: 'OpenAI',
  anthropic: 'Anthropic',
  gemini: 'Gemini',
  deepseek: 'DeepSeek',
  qwen: '通义千问',
};
const svgNS = 'http://www.w3.org/2000/svg';
let nextDialog = 0;

function el(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function button(className, label, handler) {
  const element = el('button', className, label);
  element.type = 'button';
  element.addEventListener('click', handler);
  return element;
}

function picture(path, className, alt, fallback) {
  const img = el('img', className);
  img.alt = alt;
  img.decoding = 'async';
  const safeAsset =
    typeof path === 'string' && /^\/art\/(?:[a-z0-9_-]+\/)*[a-z0-9_-]+\.webp$/.test(path);
  img.src = safeAsset ? path : fallback;
  if (safeAsset && path !== fallback) {
    img.addEventListener(
      'error',
      () => {
        img.src = fallback;
      },
      { once: true },
    );
  }
  return img;
}

function svg(tag, attributes) {
  const element = document.createElementNS(svgNS, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return element;
}

// These small diagrams are independent of the illustrated scene. Their geometry
// describes the card's family of relationships and their legend uses its own props.
const modelLabels = {
  mirror: '映照',
  geometry: '构形',
  particles: '聚散',
  flow: '流向',
  network: '联系',
  orbit: '循环',
  balance: '权衡',
  wave: '传递',
  growth: '生长',
};
const fixedAnchors = {
  mirror: [
    [54, 69],
    [160, 60],
    [266, 69],
  ],
  geometry: [
    [50, 83],
    [160, 29],
    [270, 83],
  ],
  particles: [
    [54, 62],
    [160, 62],
    [266, 62],
  ],
  flow: [
    [43, 79],
    [160, 37],
    [277, 72],
  ],
  network: [
    [52, 77],
    [148, 29],
    [264, 75],
  ],
  orbit: [
    [56, 63],
    [160, 63],
    [264, 63],
  ],
  balance: [
    [61, 64],
    [160, 77],
    [259, 64],
  ],
  wave: [
    [51, 62],
    [160, 62],
    [269, 62],
  ],
  growth: [
    [56, 84],
    [152, 66],
    [255, 31],
  ],
};
const tau = Math.PI * 2;

function drawModel(surface, kind, variation, progress, objectCount, selected) {
  const ink = '#b1cbb3',
    pale = '#f4d18c',
    palm = '#82bcae';
  const path = (d, attrs = {}) =>
    svg('path', {
      d,
      fill: 'none',
      stroke: ink,
      'stroke-width': 1.55,
      'stroke-linecap': 'round',
      'stroke-linejoin': 'round',
      ...attrs,
    });
  const circle = (x, y, r, attrs = {}) => svg('circle', { cx: x, cy: y, r, fill: pale, ...attrs });
  const parts = [];
  const phase = progress * tau;
  const seed = variation / 997;
  const wave = Math.sin(phase);
  const faded = { stroke: palm, opacity: 0.48, 'stroke-dasharray': '3 5' };
  const bright = { stroke: pale, 'stroke-width': 2.3 };
  const trail = { fill: palm, opacity: 0.78 };
  let anchors = fixedAnchors[kind].map(([x, y]) => [x, y]);

  if (kind === 'mirror') {
    parts.push(
      path('M160 12V103', { ...bright }),
      path(
        'M151 16L160 12M151 27L160 23M151 38L160 34M151 49L160 45M151 60L160 56M151 71L160 67M151 82L160 78M151 93L160 89',
        faded,
      ),
    );
    const x = 49 + progress * 25,
      y = 48 + wave * 11;
    for (const side of [1, -1]) {
      const base = side === 1 ? x : 320 - x;
      const tip = base + side * 19;
      const flag =
        'M' +
        base +
        ' ' +
        (y + 26) +
        'V' +
        (y - 1) +
        'L' +
        tip +
        ' ' +
        (y + 8) +
        'L' +
        base +
        ' ' +
        (y + 16);
      parts.push(path(flag, side === 1 ? bright : { stroke: palm, 'stroke-width': 2.3 }));
    }
    parts.push(path('M' + x + ' ' + y + 'H' + (320 - x), faded));
    anchors = [
      [x, y + 26],
      [160, 64],
      [320 - x, y + 26],
    ];
  } else if (kind === 'geometry') {
    const top = 24 + 18 * progress,
      right = 245 + 23 * progress;
    anchors = [
      [57, 84],
      [147, top],
      [right, 84],
    ];
    parts.push(
      path('M57 84L147 ' + top + ' ' + right + ' 84Z', bright),
      path('M147 ' + top + 'V84M43 96H278', faded),
    );
    for (let i = 0; i < 12; i++)
      parts.push(path('M' + (54 + i * 18) + ' 95v' + (i % 3 ? 3 : 6), { stroke: palm, opacity: 0.65 }));
  } else if (kind === 'particles') {
    parts.push(path('M135 17V98M186 17V98', faded));
    for (let i = 0; i < 32; i++) {
      const group = i % 3,
        theta = i * 2.4 + seed * tau;
      const spread = 8 + (i % 7) * 2.5;
      const x =
        53 + group * 106 + Math.cos(theta + phase * 0.45) * spread + (group - 1) * (progress - 0.5) * 17;
      const y = 62 + Math.sin(theta + phase * 0.45) * spread;
      parts.push(circle(x, y, 2 + (i % 3), { fill: [pale, palm, ink][group], opacity: 0.7 }));
    }
  } else if (kind === 'flow') {
    const route = 'M28 83C83 83 96 37 160 37S222 73 289 73';
    parts.push(
      path(route, { stroke: palm, 'stroke-width': 10, opacity: 0.18 }),
      path(route),
      path('m278 66 13 7-13 7', bright),
    );
    // A quadratic smoothstep keeps each bead on its segment of the channel.
    for (let i = 0; i < 5; i++) {
      const t = (progress + i / 5) % 1;
      const u = t < 0.5 ? 2 * t : (t - 0.5) * 2;
      const s = u * u * (3 - 2 * u);
      const x = t < 0.5 ? 28 + 132 * u : 160 + 129 * u;
      const y = t < 0.5 ? 83 - 46 * s : 37 + 36 * s;
      parts.push(circle(x, y, 3.2, { fill: i % 2 ? palm : pale }));
    }
  } else if (kind === 'network') {
    const nodes = [
      [52, 77],
      [148, 29],
      [264, 75],
      [116, 91],
      [207, 48],
      [234, 22],
    ];
    for (const [a, b] of [
      [0, 1],
      [1, 4],
      [4, 2],
      [4, 5],
      [0, 3],
      [3, 4],
      [1, 3],
    ]) {
      const [x, y] = nodes[a],
        [x2, y2] = nodes[b];
      parts.push(path('M' + x + ' ' + y + 'L' + x2 + ' ' + y2, { stroke: palm, opacity: 0.65 }));
      const t = (progress + seed + a * 0.17) % 1;
      parts.push(circle(x + (x2 - x) * t, y + (y2 - y) * t, 2.3));
    }
    for (const [x, y] of nodes) parts.push(circle(x, y, 4, trail));
  } else if (kind === 'orbit') {
    parts.push(
      svg('ellipse', {
        cx: 160,
        cy: 62,
        rx: 105,
        ry: 35,
        fill: 'none',
        stroke: ink,
        'stroke-width': 1.5,
      }),
      path('M38 62H282', faded),
    );
    for (let i = 0; i < 2; i++) {
      const angle = phase + seed * 0.8 + i * Math.PI;
      const x = 160 + 105 * Math.cos(angle),
        y = 62 + 35 * Math.sin(angle);
      parts.push(circle(x, y, i ? 5 : 8, { fill: i ? palm : pale }));
      anchors[i ? 2 : 0] = [x, y];
    }
  } else if (kind === 'balance') {
    const tilt = (progress - 0.5) * 23;
    const left = 39 - tilt,
      right = 39 + tilt;
    parts.push(path('M160 38v47m-14 9h28l-14-13z'), path('M61 ' + left + 'L259 ' + right, bright));
    for (const [x, y] of [
      [61, left],
      [259, right],
    ]) {
      parts.push(
        path('M' + (x - 23) + ' ' + (y + 31) + 'l23 -31 23 31z'),
        path('M' + (x - 24) + ' ' + (y + 32) + 'q24 21 48 0', bright),
      );
    }
    anchors = [
      [61, left + 31],
      [160, 82],
      [259, right + 31],
    ];
  } else if (kind === 'wave') {
    parts.push(path('M24 62H296', faded));
    let d = '';
    const frequency = 1.5 + (variation % 3) * 0.25;
    const height = (x) => 62 + 24 * Math.sin(((x / 272) * frequency - progress) * tau);
    for (let x = 0; x <= 272; x += 4) d += (x ? 'L' : 'M') + (24 + x) + ' ' + height(x);
    parts.push(path(d, bright));
    anchors = anchors.map(([x]) => [x, height(x - 24)]);
  } else {
    const trunk = 'M43 93Q87 92 124 73T196 52Q225 48 269 23';
    parts.push(path(trunk, { stroke: ink, 'stroke-width': 3 }));
    for (const [x, y, side] of [
      [83, 84, -1],
      [124, 73, 1],
      [164, 59, -1],
      [205, 49, 1],
      [242, 36, -1],
    ]) {
      const reach = 8 + progress * 13;
      parts.push(
        path(
          'M' +
            x +
            ' ' +
            y +
            'q' +
            side * 15 +
            ' ' +
            (-reach - 5) +
            ' ' +
            side * 26 +
            ' ' +
            -reach +
            'q5 12 ' +
            -side * 26 +
            ' ' +
            reach,
          { stroke: palm, fill: '#669d82', opacity: 0.75 },
        ),
      );
    }
  }

  const fourthAnchor = {
    mirror: [160, 24],
    geometry: [147, 84],
    particles: [121, 43],
    flow: [220, 54],
    network: [207, 48],
    orbit: [160, 27],
    balance: [160, 38],
    wave: [213, 62],
    growth: [205, 49],
  };
  anchors.push(fourthAnchor[kind]);
  const marks = anchors.slice(0, objectCount);
  marks.forEach(([x, y], i) => {
    const active = i === selected;
    parts.push(
      circle(x, y, active ? 10 : 7, {
        fill: '#24483f',
        stroke: active ? pale : ink,
        'stroke-width': active ? 2 : 1.2,
      }),
    );
    const numeral = svg('text', {
      x,
      y: y + 0.5,
      fill: active ? '#ffdf9e' : '#e3ecd8',
      'font-size': active ? 10 : 8,
      'font-family': 'system-ui, sans-serif',
      'font-weight': '650',
      'text-anchor': 'middle',
      'dominant-baseline': 'middle',
    });
    numeral.textContent = String(i + 1);
    parts.push(numeral);
  });
  surface.replaceChildren(...parts);
}

function modelPanel(concept, variation, uid, expanded) {
  const kind = Object.hasOwn(modelLabels, concept.model) ? concept.model : 'network';
  const objects = Array.isArray(concept.objects)
    ? concept.objects.filter((item) => typeof item === 'string')
    : [];
  const details = el('details', 'round-model');
  details.open = expanded;
  const summary = el('summary', 'round-model-heading');
  const title = el('span');
  title.append(icon('sliders'), '场景观察');
  const summaryEnd = el('span', 'round-model-type', modelLabels[kind] + '模型');
  summaryEnd.append(icon('right'));
  summary.append(title, summaryEnd);
  const body = el('div', 'round-model-body');
  const slate = el('div', 'round-slate');
  const diagram = svg('svg', {
    viewBox: '0 0 320 113',
    class: 'round-model-svg',
    role: 'img',
    'aria-label': concept.term + '的' + modelLabels[kind] + '关系图。' + objects.join('、'),
  });
  slate.append(diagram);
  const legend = el('div', 'round-model-legend');
  legend.setAttribute('role', 'group');
  legend.setAttribute('aria-label', '定位场景物件');
  const plays = el('div', 'round-model-controls');
  const scrub = el('input', 'round-model-range');
  scrub.type = 'range';
  scrub.min = '0';
  scrub.max = '100';
  scrub.value = '28';
  scrub.id = uid + '-model-range';
  scrub.setAttribute('aria-label', '演示进度');
  const play = button('round-play', '', togglePlay);
  const position = el('output', 'round-progress-value', '28%');
  position.setAttribute('for', scrub.id);
  position.setAttribute('aria-hidden', 'true');
  plays.append(play, scrub, position);

  let progress = 0.28,
    selected = 0,
    frame = 0,
    previous = 0,
    lastPaint = 0;
  let playing = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let disposed = false;
  function draw() {
    drawModel(diagram, kind, variation, progress, objects.length, selected);
    const value = String(Math.round(progress * 100));
    scrub.value = value;
    position.textContent = value + '%';
  }
  function pauseFrame() {
    if (frame) cancelAnimationFrame(frame);
    frame = previous = lastPaint = 0;
  }
  function tick(time) {
    frame = 0;
    if (disposed || !details.open || !playing || document.hidden) return;
    if (!previous) previous = time;
    const dt = Math.min(time - previous, 160);
    previous = time;
    progress = (progress + dt / 9000) % 1;
    if (time - lastPaint >= 65) {
      draw();
      lastPaint = time;
    }
    frame = requestAnimationFrame(tick);
  }
  function sync() {
    pauseFrame();
    play.replaceChildren(playSymbol(playing), document.createTextNode(playing ? '暂停' : '播放'));
    play.setAttribute('aria-label', playing ? '暂停模型演示' : '播放模型演示');
    if (!disposed && details.open && playing && !document.hidden) frame = requestAnimationFrame(tick);
  }
  function togglePlay() {
    playing = !playing;
    sync();
  }
  objects.forEach((object, i) => {
    const chip = button('round-object', '', () => {
      selected = i;
      [...legend.children].forEach((item, index) =>
        item.setAttribute('aria-pressed', String(index === i)),
      );
      draw();
    });
    chip.append(el('span', 'round-object-no', String(i + 1)), el('span', '', object));
    chip.setAttribute('aria-pressed', String(i === selected));
    legend.append(chip);
  });
  scrub.addEventListener('input', () => {
    playing = false;
    progress = Number(scrub.value) / 100;
    sync();
    draw();
  });
  details.addEventListener('toggle', sync);
  document.addEventListener('visibilitychange', sync);
  body.append(slate, legend, plays);

  const readings = [
    ['情境', concept.example],
    ['边界', concept.boundary],
  ].filter(([, text]) => typeof text === 'string' && text);
  if (readings.length) {
    const ref = el('div', 'round-readings');
    const selectors = el('div', 'round-reading-choices');
    selectors.setAttribute('role', 'group');
    selectors.setAttribute('aria-label', '观察材料');
    const excerpt = el('p', 'round-excerpt', readings[0][1]);
    excerpt.id = uid + '-excerpt';
    excerpt.setAttribute('aria-live', 'polite');
    readings.forEach(([label, text], i) => {
      const choice = button('round-reading-choice', label, () => {
        Array.from(selectors.children).forEach((item, j) =>
          item.setAttribute('aria-pressed', String(i === j)),
        );
        excerpt.textContent = text;
      });
      choice.setAttribute('aria-pressed', String(i === 0));
      choice.setAttribute('aria-controls', excerpt.id);
      selectors.append(choice);
    });
    ref.append(selectors, excerpt);
    body.append(ref);
  }
  details.append(summary, body);
  draw();
  sync();
  return {
    element: details,
    stop() {
      disposed = true;
      pauseFrame();
      document.removeEventListener('visibilitychange', sync);
    },
  };
}

function playSymbol(pausedButton) {
  const symbol = svg('svg', { viewBox: '0 0 16 16', 'aria-hidden': 'true', class: 'round-play-symbol' });
  symbol.append(
    svg('path', {
      d: pausedButton ? 'M5 3.5v9m6-9v9' : 'm5 3 7.5 5L5 13Z',
      fill: pausedButton ? 'none' : 'currentColor',
      stroke: 'currentColor',
      'stroke-width': 1.8,
      'stroke-linecap': 'round',
      'stroke-linejoin': 'round',
    }),
  );
  return symbol;
}

function createScene(session, uid, expanded) {
  const category = Object.hasOwn(domains, session.category) ? session.category : 'general';
  const teacher = Object.hasOwn(teachers, session.teacher) ? session.teacher : 'guide';
  const visual = session.visual || {};
  const revealed = session.stage !== 'guess' && session.concept;
  const seed = Math.abs(Math.trunc(Number(visual.variation) || 0)) % 1000;
  const scene = typeof session.scene === 'string' ? session.scene : '群岛探索';
  const side = el('aside', 'round-scene');
  side.setAttribute('aria-label', '岛上场景');
  const art = el('figure', 'round-figure');
  art.dataset.revealed = String(Boolean(revealed));
  const fallback = '/art/' + category + '.webp';
  const backdrop = picture(visual.backdrop || fallback, 'round-backdrop', '', fallback);
  if (revealed && visual.backdrop?.startsWith('/art/concepts/')) {
    backdrop.classList.add('round-concept-art');
    backdrop.style.objectPosition = '50% 48%';
  } else {
    backdrop.style.objectPosition = 35 + (seed % 32) + '% ' + (32 + (Math.floor(seed / 9) % 30)) + '%';
  }
  const sparks = el('div', 'round-sparks');
  sparks.setAttribute('aria-hidden', 'true');
  for (let i = 0; i < 8; i++) {
    const light = el('i');
    light.style.left = 10 + ((seed * 7 + i * 23) % 83) + '%';
    light.style.top = 12 + ((seed + i * 17) % 72) + '%';
    light.style.animationDelay = '-' + ((seed + i * 13) % 67) / 10 + 's';
    sparks.append(light);
  }
  const caption = el('figcaption', 'round-figcaption');
  const location = el('span', 'round-location');
  location.append(icon('pin'), session.mode?.group || [domains[category], session.scope].filter(Boolean).join(' · '));
  const name = el('h3', 'round-scene-title', session.mode ? session.mode.title : scene);
  caption.append(location, name);

  const resident = el('div', 'round-resident');
  const residentName = typeof visual.residentName === 'string' ? visual.residentName : '当地居民';
  resident.append(
    picture(visual.resident, 'round-resident-image', '', '/art/' + teacher + '.webp'),
    el('span', 'round-resident-title', '此地居民'),
    el('strong', 'round-resident-name', residentName),
  );
  art.append(backdrop, sparks, caption);
  if (!session.mode || visual.residentName) art.append(resident);
  side.append(art);
  if (session.mode) side.append(el('p', 'round-setting', scene));
  const trackSlot = el('div', 'round-track-slot');
  side.append(trackSlot);
  let model = null;
  if (revealed) {
    model = modelPanel(session.concept, seed, uid, expanded);
    side.append(model.element);
    const experiment = experimentFor(session.concept.id);
    if (experiment) side.append(experiment);
  }
  return { element: side, model, trackSlot };
}

// The training track shows what the player has already put on the table and
// what the current step asks for, so progress is visible inside each act.
function trainingTrack(session) {
  const rows = Array.isArray(session.track) ? session.track : [];
  if (!rows.length) return null;
  const done = rows.filter((row) => row.state === 'done').length;
  const required = rows.filter((row) => row.state !== 'optional' || row.text).length;
  const box = el('details', 'round-track');
  box.open = true;
  const summary = el('summary', 'round-track-heading');
  const title = el('span');
  title.append(icon('route'), '训练轨迹');
  const count = el('span', 'round-track-count', done + ' / ' + required);
  summary.append(title, count);
  const meter = el('div', 'round-track-meter');
  meter.setAttribute('role', 'progressbar');
  meter.setAttribute('aria-label', '已完成的训练步骤');
  meter.setAttribute('aria-valuemin', '0');
  meter.setAttribute('aria-valuemax', String(required));
  meter.setAttribute('aria-valuenow', String(done));
  const fill = el('i');
  fill.style.width = Math.round((100 * done) / Math.max(required, 1)) + '%';
  meter.append(fill);
  box.append(summary, meter);
  const frame = session.frame;
  if (frame && typeof frame.muscle === 'string') {
    const brief = el('dl', 'round-frame');
    for (const [label, value] of [['练', frame.muscle], ['留下', frame.evidence]]) {
      if (typeof value === 'string' && value) brief.append(el('dt', '', label), el('dd', '', value));
    }
    box.append(brief);
  }
  const list = el('ol', 'round-track-list');
  const current = rows.findIndex((row) => row.state === 'current');
  const tail = current < 0 ? rows.length : current + 3;
  let act = '';
  let hidden = 0;
  rows.forEach((row, i) => {
    if (rows.length > 8 && i >= tail && row.state !== 'done') {
      hidden++;
      return;
    }
    if (row.act && row.act !== act) {
      act = row.act;
      list.append(el('li', 'round-track-act', act));
    }
    const item = el('li', 'round-track-step');
    item.dataset.state = row.state;
    if (row.state === 'current') item.setAttribute('aria-current', 'step');
    const mark = el('span', 'round-track-mark');
    if (row.state === 'done') mark.append(icon('check'));
    else mark.textContent = row.state === 'optional' ? '·' : String(i + 1);
    const body = el('div', 'round-track-body');
    const label = el('strong', '', row.label);
    if (row.state === 'optional') label.append(el('small', '', '可选'));
    body.append(label);
    const detail = row.text || (row.state !== 'done' ? row.goal : '');
    if (detail) body.append(el('p', row.text ? 'round-track-text' : 'round-track-goal', detail));
    item.append(mark, body);
    list.append(item);
  });
  if (hidden) list.append(el('li', 'round-track-more', '后面还有 ' + hidden + ' 步'));
  box.append(list);
  requestAnimationFrame(() => {
    const active = list.querySelector('[aria-current=step]');
    if (active) list.scrollTop = Math.max(0, active.offsetTop - list.offsetTop - 60);
  });
  return box;
}

function stepper(stage) {
  const list = el('ol', 'round-acts');
  list.setAttribute('aria-label', '本局的四幕进度');
  const index = stage === 'done' ? acts.length : acts.findIndex((act) => act.id === stage);
  acts.forEach((act, i) => {
    const item = el('li', 'round-act');
    if (i < index) item.classList.add('round-act-complete');
    if (i === index) item.setAttribute('aria-current', 'step');
    const seal = el('span', 'round-act-seal');
    seal.append(icon(i < index ? 'check' : act.symbol));
    const label = el('span', '', act.name);
    item.append(seal, label);
    list.append(item);
  });
  return list;
}

function speakerFor(turn, session, teacher) {
  if (turn.role === 'user') return '你';
  if (turn.role === 'resident' || turn.speaker === 'resident')
    return session.visual?.residentName || '岛民';
  return teacher.name;
}

function transcript(session, teacher, teacherId, uid) {
  const wrap = el('section', 'round-conversation');
  const heading = el('div', 'round-conversation-heading');
  const identity = el('div', 'round-identity');
  const names = el('div');
  names.append(
    el('strong', 'round-teacher-name', teacher.name),
    el('span', 'round-teacher-title', teacher.title),
  );
  identity.append(
    picture('/art/' + teacherId + '.webp', 'round-teacher-image', '', '/art/guide.webp'),
    names,
  );
  const provider =
    typeof session.provider === 'string' ? session.provider : session.provider?.id || 'local';
  const service = el('div', 'round-service', services[provider] || '在线导师');
  service.title = provider === 'local' ? '使用本地词卡的线索与边界练习' : '随行导师使用的模型服务';
  heading.append(identity, service);
  const lines = el('div', 'round-lines');
  lines.tabIndex = 0;
  lines.setAttribute('role', 'log');
  lines.setAttribute('aria-label', '本局完整对话');
  lines.setAttribute('aria-live', 'off');
  lines.id = uid + '-transcript';
  for (const turn of session.turns || []) {
    const own = turn.role === 'user';
    const resident = !own && turn.speaker === 'resident';
    const row = el(
      'div',
      'round-message' + (own ? ' round-own-message' : resident ? ' round-resident-message' : ''),
    );
    const speaker = el('span', 'round-message-speaker', speakerFor(turn, session, teacher));
    if (resident) speaker.append(el('small', '', '岛民'));
    const tone = turn.tag && ['pass', 'gap', 'hint', 'note'].includes(turn.tag.tone) ? turn.tag.tone : '';
    if (tone && typeof turn.tag.text === 'string') {
      const chip = el('span', 'round-tag', turn.tag.text);
      chip.dataset.tone = tone;
      speaker.append(chip);
    }
    row.append(speaker, el('p', 'round-bubble', turn.text));
    lines.append(row);
  }
  wrap.append(heading, lines);
  if (session.notice) {
    const note = el('p', 'round-notice', String(session.notice));
    note.setAttribute('role', 'status');
    wrap.append(note);
  }
  return { element: wrap, lines };
}

function finishedCard(session, close) {
  const card = session.card || {};
  const entry = el('article', 'round-card');
  const strap = el('div', 'round-card-strap');
  strap.append(icon('journal'), card.partial ? '未完手记' : '本质卡');
  const title = el('h3', '', card.name || card.title || card.term || '本次回望');
  const term = card.term && card.term !== title.textContent
    ? el('p', 'round-card-term', (session.mode ? '本局主题 · ' : '原词 · ') + card.term)
    : null;
  entry.append(strap, title);
  if (term) entry.append(term);
  const fields = el('dl', 'round-card-fields');
  for (const [label, value] of cardFields(card)) {
    if (value) fields.append(el('dt', '', label), el('dd', '', value));
  }
  entry.append(fields);
  const finish = button('round-submit round-finish', '', close);
  finish.append(icon('check'), '完成探索');
  entry.append(finish);
  return entry;
}

function composer(session, act, uid, draft, submit) {
  const form = el('form', 'round-form');
  const label = el('label', 'round-input-label', act.prompt);
  const field = el('textarea', 'round-input');
  field.id = uid + '-answer';
  label.htmlFor = field.id;
  field.placeholder = act.placeholder;
  field.rows = act.id === 'guess' ? 1 : 2;
  field.value = draft;
  const tools = el('div', 'round-form-tools');
  const actions = el('div', 'round-actions');
  const more = el('details', 'round-more-actions');
  const secondary = el('div', 'round-actions');
  more.append(el('summary', '', '更多操作'), secondary);
  const primary = new Set(['hint', 'reveal', 'selfcheck', 'finish', 'revise', 'inquire', 'cancel']);
  for (const action of session.actions || []) {
    const choice = button('round-action', action.label, () => submit({ action: action.id }));
    choice.dataset.action = action.id;
    (primary.has(action.id) ? actions : secondary).append(choice);
  }
  if (!session.mode) {
    secondary.append(button('round-action', '查看口令', () => submit({ text: '口令' }, true)));
    if (session.stage === 'guess') {
      const seal = button('round-action', '封存这条预测', () => {
        if (field.value.trim()) submit({ text: '封存 ' + field.value.trim() });
        else field.focus();
      });
      seal.title = '在回答框写下猜想，再封存到本质卡';
      secondary.append(seal);
    }
    if (session.calibrationSlot) {
      const label = el('label', 'round-calibration', '此刻的把握');
      const select = el('select');
      for (const [value, title] of [['', '选择把握'], ['1', '1 · 很没把握'], ['2', '2'], ['3', '3'], ['4', '4'], ['5', '5 · 很有把握']]) {
        const option = el('option', '', title);
        option.value = value;
        select.append(option);
      }
      select.value = session.calibration?.[session.calibrationSlot] || '';
      select.addEventListener('change', () => {
        if (select.value) submit({ text: '把握 ' + select.value }, true);
      });
      label.append(select);
      secondary.append(label);
    }
    secondary.append(button('round-action', '提前收卡', () => submit({ text: '收' })));
  }
  const send = el('button', 'round-submit');
  send.type = 'submit';
  send.append(el('span', '', '发送'), icon('arrow'));
  send.disabled = !field.value.trim();
  const checks = precisionChecks(session.rubric, uid);
  if (checks) field.setAttribute('aria-describedby', checks.element.id);
  checks?.update(field.value);
  field.addEventListener('input', () => {
    send.disabled = !field.value.trim();
    checks?.update(field.value);
  });
  field.addEventListener('keydown', (event) => {
    if (event.isComposing || event.keyCode === 229 || event.key !== 'Enter') return;
    if (event.ctrlKey || event.metaKey || (act.id === 'guess' && !event.shiftKey)) {
      event.preventDefault();
      if (field.value.trim()) form.requestSubmit();
    }
  });
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const text = field.value.trim();
    if (text) submit({ text });
  });
  tools.append(actions, send);
  form.append(label, field);
  if (checks) form.append(checks.element);
  form.append(tools);
  if (secondary.childElementCount) form.append(more);
  return { element: form, field, send };
}

// Mirrors framework.assess on the server: the page shows the same checks live
// while the player writes, before anything is sent.
const mathSigns = /[=≠<>≤≥±∝∈∉⊂⊆∥⊥·×÷√∑∫→]/;
function folded(text) {
  return String(text).normalize('NFKC').toLowerCase();
}
function meaningfulLength(text) {
  return [...text].filter((c) => /[\p{L}\p{N}\p{M}\p{S}]/u.test(c)).length;
}
function precisionChecks(rubric, uid) {
  const list = Array.isArray(rubric?.checks) ? rubric.checks : [];
  if (!list.length) return null;
  const box = el('div', 'round-checks');
  box.id = uid + '-checks';
  if (typeof rubric.goal === 'string' && rubric.goal) {
    const goal = el('p', 'round-checks-goal');
    goal.append(el('b', '', '这一步'), rubric.goal);
    box.append(goal);
  }
  const chips = el('ul', 'round-check-list');
  chips.setAttribute('aria-label', '回答精确度自查');
  const items = list.map((check) => {
    const chip = el('li', 'round-check');
    chip.title = typeof check.tip === 'string' ? check.tip.replace('「{word}」', '这个词') : '';
    chips.append(chip);
    return { check, chip };
  });
  box.append(chips);
  function update(value) {
    const text = folded(value || '');
    const empty = !text.trim();
    const length = meaningfulLength(value || '');
    for (const { check, chip } of items) {
      const words = Array.isArray(check.any) ? check.any : [];
      const hit = words.find((word) => word && text.includes(folded(word))) || '';
      let state = 'idle',
        label = check.label;
      if (check.kind === 'limit') {
        state = empty ? 'idle' : length <= check.limit ? 'met' : 'warn';
        label = length + ' / ' + check.limit + ' 字';
      } else if (check.kind === 'need') {
        const met = hit || (check.math && mathSigns.test(value || ''));
        state = met ? 'met' : 'idle';
      } else if (hit) {
        state = 'warn';
        label = check.label.replace(/^不用|^避开/, '') + '「' + hit + '」';
      } else state = empty ? 'idle' : 'met';
      chip.dataset.state = state;
      chip.textContent = (state === 'met' ? '✓ ' : state === 'warn' ? '! ' : '○ ') + label;
    }
  }
  return { element: box, update };
}

async function exchange(path, init) {
  let response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new Error('暂时连不上群岛服务。你的文字还在，可以重新发送。');
  }
  let body;
  try {
    body = await response.json();
  } catch {
    throw new Error('群岛服务暂时没有返回回合，请稍后重试。');
  }
  if (!response.ok) {
    const error = new Error(typeof body?.error === 'string' ? body.error : '导师暂时无法回应，请重试。');
    error.status = response.status;
    throw error;
  }
  if (!body?.id || ![...acts.map((act) => act.id), 'practice', 'done'].includes(body.stage))
    throw new Error('收到的回合不完整，请重试。');
  return body;
}

const announcedCards = new Set();

export function openRound(initial, options = {}) {
  const uid = 'round-' + ++nextDialog;
  const opener = document.activeElement;
  const dialog = el('dialog', 'round-dialog');
  dialog.setAttribute('aria-labelledby', uid + '-title');
  const shell = el('div', 'round-shell');
  const header = el('header', 'round-header');
  const titles = el('div', 'round-header-titles');
  const brand = el('div', 'round-brand');
  brand.append(icon('compass'), '失语群岛');
  const heading = el('h2', 'round-title');
  heading.id = uid + '-title';
  heading.tabIndex = -1;
  titles.append(brand, heading);
  const close = button('round-close', '', dismiss);
  close.append(icon('x'));
  close.setAttribute('aria-label', '关闭探索，返回大厅');
  close.title = '返回大厅';
  const nav = el('div', 'round-progress');
  header.append(titles, nav, close);

  const body = el('div', 'round-body');
  const sceneSlot = el('div', 'round-scene-slot');
  const panel = el('div', 'round-panel');
  body.append(sceneSlot, panel);
  const live = el('div', 'round-sr');
  live.setAttribute('role', 'status');
  live.setAttribute('aria-live', 'polite');
  live.setAttribute('aria-atomic', 'true');
  const error = el('p', 'round-error');
  error.setAttribute('role', 'alert');
  error.hidden = true;
  shell.append(header, body, live);
  dialog.append(shell);

  let session = initial,
    currentInput = null,
    currentModel = null,
    trackSlot = el('div'),
    sceneKey = '';
  let busy = false,
    closed = false,
    restoreScroll = 0;

  function captureCard() {
    if (session.stage !== 'done' || !session.card || announcedCards.has(session.id) || !options.onCard)
      return;
    announcedCards.add(session.id);
    options.onCard(
      {
        ...session.card,
        sessionId: session.id,
        conceptId: session.concept?.id,
        teacher: session.teacher,
        category: session.category,
        scope: session.scope,
        scene: session.scene,
        visual: session.visual,
      },
      session,
    );
  }
  function afterClose() {
    if (closed) return;
    closed = true;
    if (restoreScroll) cancelAnimationFrame(restoreScroll);
    currentModel?.stop();
    dialog.remove();
    document.documentElement.classList.remove('round-visible');
    options.onClose?.(session);
    if (opener?.isConnected && !opener.disabled) opener.focus({ preventScroll: true });
  }
  function dismiss() {
    if (dialog.open) dialog.close();
    afterClose();
  }
  function markBusy(pending) {
    busy = pending;
    if (!currentInput) return;
    currentInput.field.readOnly = pending;
    currentInput.send.disabled = pending || !currentInput.field.value.trim();
    currentInput.send.firstChild.textContent = pending ? '回应中…' : '发送';
    for (const choice of currentInput.element.querySelectorAll('.round-action, select')) choice.disabled = pending;
    currentInput.element.setAttribute('aria-busy', String(pending));
  }
  function announceLatest() {
    const last = (session.turns || []).at(-1);
    live.textContent = session.stage === 'done' ? '本次练习已收入航行手记。' : last?.text || '';
  }
  function render(draft = '', focusComposer = false) {
    const done = session.stage === 'done';
    const mode = session.mode;
    const act = mode ? { id: 'practice', prompt: mode.label || '你的回答', placeholder: '写下你的想法…' }
      : acts.find((item) => item.id === session.stage) || acts[3];
    const teacherId = Object.hasOwn(teachers, session.teacher) ? session.teacher : 'guide';
    heading.textContent = done ? '航行手记' : mode ? mode.title : act.number + ' · ' + act.name;
    if (mode) {
      const status = done ? (session.card?.partial ? '提前收局' : '练习完成')
        : [mode.label, mode.step + ' / ' + mode.total].join(' · ');
      nav.replaceChildren(el('span', 'round-practice-status', status));
    } else if (done && session.card?.partial) {
      nav.replaceChildren(el('span', 'round-practice-status', '提前收局'));
    } else nav.replaceChildren(stepper(session.stage));
    const revealed = session.stage === 'guess' ? '' : session.concept?.id;
    const nextKey = JSON.stringify([session.scene, session.visual, revealed]);
    if (nextKey !== sceneKey) {
      const expanded =
        currentModel?.element.open ??
        window.matchMedia('(min-width: 760px) and (min-height: 720px)').matches;
      currentModel?.stop();
      const scene = createScene(session, uid, expanded);
      currentModel = scene.model;
      trackSlot = scene.trackSlot;
      sceneSlot.replaceChildren(scene.element);
      sceneKey = nextKey;
    }
    const track = trainingTrack(session);
    if (track && trackSlot.firstChild?.open === false) track.open = false;
    trackSlot.replaceChildren(...(track ? [track] : []));
    error.hidden = true;
    error.textContent = '';
    const { element: dialogue, lines } = transcript(session, teachers[teacherId], teacherId, uid);
    currentInput = null;
    if (done) {
      const history = el('details', 'round-history');
      const summary = el('summary', '', '回看本局对话');
      summary.append(icon('right'));
      history.append(summary, dialogue);
      history.addEventListener('toggle', () => {
        if (history.open) lines.scrollTop = lines.scrollHeight;
      });
      panel.replaceChildren(finishedCard(session, dismiss), history, error);
    } else {
      if (session.concept && session.stage !== 'guess') {
        const subject = el('div', 'round-subject');
        subject.append(
          icon('book-open'),
          el('span', '', '本局词语'),
          el('strong', '', session.concept.term),
        );
        dialogue.prepend(subject);
      }
      currentInput = composer(session, act, uid, draft, submit);
      panel.replaceChildren(dialogue, error, currentInput.element);
    }
    if (restoreScroll) cancelAnimationFrame(restoreScroll);
    restoreScroll = requestAnimationFrame(() => {
      restoreScroll = 0;
      lines.scrollTop = lines.scrollHeight;
      if (focusComposer && !closed) {
        // Use preventScroll to retain the player's place in a short mobile viewport.
        // On touch screens, keep the new question visible without opening the keyboard.
        if (currentInput && window.matchMedia('(pointer: fine)').matches)
          currentInput.field.focus({ preventScroll: true });
        else if (done) heading.focus({ preventScroll: true });
      }
    });
    captureCard();
  }
  async function submit(turn, preserveDraft = false) {
    if (busy || closed || session.stage === 'done') return;
    const originalStage = session.stage;
    const originalStep = session.mode?.step;
    const draft = currentInput?.field.value || '';
    const path = '/api/sessions/' + encodeURIComponent(session.id);
    const payload = { ...turn };
    if (session.revision !== undefined) payload.revision = session.revision;
    error.hidden = true;
    markBusy(true);
    live.textContent = '导师正在回应。';
    try {
      session = await exchange(path + '/turn', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!closed) {
        const keepDraft = (preserveDraft || !turn.text) && originalStage === session.stage && originalStep === session.mode?.step;
        render(keepDraft ? draft : '', true);
        announceLatest();
      } else captureCard();
    } catch (failure) {
      if (closed) return;
      let message = failure.message;
      if (failure.status === 409) {
        try {
          session = await exchange(path);
          if (closed) {
            captureCard();
            return;
          }
          render(originalStage === session.stage && originalStep === session.mode?.step ? draft : '', true);
          message = '已同步到最新一轮。请查看导师的回应后继续。';
        } catch {
          message = '回合同步暂时失败。请返回大厅，再继续上次航行。';
        }
      }
      error.textContent = message;
      error.hidden = false;
      live.textContent = '';
    } finally {
      if (!closed) markBusy(false);
    }
  }

  dialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    dismiss();
  });
  dialog.addEventListener('close', afterClose);
  let pressedBackdrop = false;
  function outside(event) {
    const b = dialog.getBoundingClientRect();
    return (
      event.target === dialog &&
      (event.clientX < b.left ||
        event.clientX > b.right ||
        event.clientY < b.top ||
        event.clientY > b.bottom)
    );
  }
  dialog.addEventListener('pointerdown', (event) => {
    pressedBackdrop = outside(event);
  });
  dialog.addEventListener('click', (event) => {
    if (pressedBackdrop && outside(event)) dismiss();
    pressedBackdrop = false;
  });
  document.body.append(dialog);
  document.documentElement.classList.add('round-visible');
  render();
  dialog.showModal();
  heading.focus({ preventScroll: true });
  return dialog;
}
