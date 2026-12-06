// These four experiments use explicit physical or mathematical assumptions.
// The rest of the catalog uses the illustrated scene and its relationship model.
const ns = 'http://www.w3.org/2000/svg';
const gold = '#f3d38d',
  green = '#90c6ab',
  ink = '#c0d1c1';

function shape(name, attrs) {
  const node = document.createElementNS(ns, name);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}
function line(x1, y1, x2, y2, color = ink, dash = '') {
  return shape('line', { x1, y1, x2, y2, stroke: color, 'stroke-width': 1.8, 'stroke-dasharray': dash });
}
function dot(cx, cy, r = 3, fill = gold) {
  return shape('circle', { cx, cy, r, fill });
}
function label(x, y, value) {
  const node = shape('text', { x, y, fill: '#fff9e5', 'font-size': 10 });
  node.textContent = value;
  return node;
}
function arrow(x1, y1, x2, y2, color) {
  const angle = Math.atan2(y2 - y1, x2 - x1);
  const segments = [line(x1, y1, x2, y2, color)];
  for (const offset of [-0.48, 0.48]) {
    segments.push(
      line(x2, y2, x2 - 7 * Math.cos(angle + offset), y2 - 7 * Math.sin(angle + offset), color),
    );
  }
  return segments;
}

const experiments = {
  'phy-refraction': {
    title: '改变光线入水的角度',
    control: '入射角',
    min: 0,
    max: 80,
    step: 1,
    start: 40,
    assumption: '光从空气进入水。两种介质的折射率分别取 1.00 和 1.33，角度从法线量起。',
    draw(angle, svg) {
      const incoming = (angle * Math.PI) / 180;
      const outgoing = Math.asin(Math.sin(incoming) / 1.33);
      const x = 155,
        y = 55;
      svg.append(
        shape('rect', { x: 0, y, width: 310, height: 59, fill: '#2a6270' }),
        line(0, y, 310, y),
        line(x, 4, x, 110, ink, '4 4'),
        ...arrow(x - 50 * Math.sin(incoming), y - 50 * Math.cos(incoming), x, y, gold),
        ...arrow(x, y, x + 53 * Math.sin(outgoing), y + 53 * Math.cos(outgoing), green),
        label(8, 19, '空气'),
        label(8, 85, '水'),
        label(165, 16, '法线'),
      );
      return '入射角 ' + angle + '°　折射角 ' + ((outgoing * 180) / Math.PI).toFixed(1) + '°';
    },
  },
  'math-derivative': {
    title: '让割线靠近切线',
    control: '时间间隔 Δt',
    min: 0.05,
    max: 2,
    step: 0.05,
    start: 1.2,
    assumption: '用示例水位函数 y=t² 观察 t=1。缩短测量间隔，看平均变化率怎样趋近瞬时变化率。',
    draw(h, svg) {
      const x = (t) => 32 + t * 80,
        y = (v) => 100 - v * 9;
      const samples = [];
      for (let i = 0; i <= 62; i++) {
        const t = i / 20;
        samples.push((i ? 'L' : 'M') + x(t) + ' ' + y(t * t));
      }
      const t2 = 1 + h;
      svg.append(
        line(24, 100, 296, 100),
        line(32, 106, 32, 8),
        shape('path', { d: samples.join(' '), stroke: green, fill: 'none', 'stroke-width': 2 }),
        line(x(0.5), y(0), x(3.2), y(5.4), ink, '4 3'),
        line(x(1), y(1), x(t2), y(t2 * t2), gold),
        dot(x(1), y(1)),
        dot(x(t2), y(t2 * t2)),
        label(44, 18, '水位 y'),
        label(260, 111, '时间 t'),
      );
      return 'Δt = ' + h.toFixed(2) + '　割线斜率 ' + (2 + h).toFixed(2) + '　切线斜率 2';
    },
  },
  'chem-reaction-order': {
    title: '浓度改变，速率怎样变',
    control: '浓度倍数',
    min: 0.5,
    max: 2,
    step: 0.05,
    start: 1,
    assumption: '选取满足 v=k[A]² 的反应。固定温度和其他条件，两根柱分别显示浓度比和初速比。',
    draw(c, svg) {
      const rate = c * c;
      svg.append(line(36, 88, 282, 88));
      for (const [x, v, color, text] of [
        [81, c, green, '浓度'],
        [196, rate, gold, '初速'],
      ]) {
        svg.append(
          shape('rect', { x, y: 88 - 17 * v, width: 37, height: 17 * v, rx: 3, fill: color }),
          label(x, 103, text),
          label(x, 82 - 17 * v, v.toFixed(2) + '×'),
        );
      }
      return '浓度为原来的 ' + c.toFixed(2) + ' 倍　初速为 ' + rate.toFixed(2) + ' 倍';
    },
  },
  'bio-osmosis': {
    title: '观察水的净移动方向',
    control: '右侧溶质单位数',
    min: 1,
    max: 9,
    step: 1,
    start: 6,
    assumption:
      '两侧等温、等压、等体积。膜允许水通过，阻挡同一种溶质。左侧固定为 5 个单位，观察调节后的初始净流向。',
    draw(right, svg) {
      svg.append(line(155, 7, 155, 104, ink, '3 3'), label(48, 16, '左侧'), label(214, 16, '右侧'));
      for (const [n, origin] of [
        [5, 35],
        [right, 204],
      ]) {
        for (let i = 0; i < n; i++)
          svg.append(dot(origin + (i % 3) * 19, 32 + Math.floor(i / 3) * 16, 3.6, green));
      }
      if (right !== 5) svg.append(...arrow(right > 5 ? 115 : 195, 80, right > 5 ? 195 : 115, 80, gold));
      else svg.append(...arrow(132, 75, 177, 75, gold), ...arrow(177, 87, 132, 87, gold));
      return (
        '左侧 5　右侧 ' +
        right +
        '　' +
        (right === 5 ? '两侧仍有水分子交换，净流量为零' : right > 5 ? '水净流向右侧' : '水净流向左侧')
      );
    },
  },
};

export function experimentFor(id) {
  const spec = experiments[id];
  if (!spec) return null;
  const box = document.createElement('details');
  box.className = 'round-experiment';
  const summary = document.createElement('summary');
  summary.textContent = '动手验证 · ' + spec.title;
  const body = document.createElement('div');
  const note = document.createElement('p');
  note.textContent = spec.assumption;
  const graph = shape('svg', { viewBox: '0 0 310 114', role: 'img', 'aria-label': spec.title });
  const control = document.createElement('label');
  control.textContent = spec.control;
  const slider = document.createElement('input');
  slider.type = 'range';
  slider.min = spec.min;
  slider.max = spec.max;
  slider.step = spec.step;
  slider.value = spec.start;
  const result = document.createElement('output');
  result.setAttribute('aria-live', 'polite');
  const update = () => {
    graph.replaceChildren();
    result.textContent = spec.draw(Number(slider.value), graph);
  };
  slider.addEventListener('input', update);
  control.append(slider);
  body.append(note, graph, control, result);
  box.append(summary, body);
  update();
  return box;
}
