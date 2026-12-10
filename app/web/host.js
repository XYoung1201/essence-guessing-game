// AI-hosted round: the model leads the conversation by the skill's rules.
// The DeepSeek key travels in a request header on each turn and is kept only in this browser.
import { icon } from './icons.js';

const COMMANDS = ['提示', '再来一条', '认输', '出戏', '跳到命名', '口令', '收'];
let nextId = 0;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export async function hostRequest(path, key, payload) {
  let response;
  try {
    response = await fetch(path, {
      method: payload ? 'POST' : 'GET',
      headers: payload ? { 'Content-Type': 'application/json', 'X-DeepSeek-Key': key } : {},
      body: payload ? JSON.stringify(payload) : undefined,
    });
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

function paragraphs(text) {
  const box = el('div', 'host-text');
  for (const part of text.replace(/\*\*(.+?)\*\*/g, '$1').split(/\n{2,}/)) {
    const p = el('p');
    part.split('\n').forEach((line, i) => {
      if (i) p.append(document.createElement('br'));
      p.append(line);
    });
    box.append(p);
  }
  return box;
}

export function openHost(initial, { getKey, onCard, onClose, title }) {
  let session = initial,
    busy = false;
  const uid = 'host-' + ++nextId;
  const dialog = el('dialog', 'round-dialog host-dialog');
  dialog.setAttribute('aria-labelledby', uid + '-title');
  const header = el('header', 'round-header');
  const titles = el('div', 'round-header-titles');
  const brand = el('div', 'round-brand');
  brand.append(icon('compass'), '失语群岛 · AI 主持');
  const heading = el('h2', 'round-title', title);
  heading.id = uid + '-title';
  titles.append(brand, heading);
  const stage = el('span', 'host-act');
  const close = el('button', 'round-close');
  close.type = 'button';
  close.append(icon('x'));
  close.setAttribute('aria-label', '关闭对局，返回大厅');
  close.addEventListener('click', () => dialog.close());
  header.append(titles, stage, close);

  const log = el('div', 'host-log');
  log.setAttribute('aria-live', 'polite');
  const error = el('p', 'round-error host-error');
  error.setAttribute('role', 'alert');
  const chips = el('div', 'host-chips');
  for (const word of COMMANDS) {
    const chip = el('button', 'pill', word);
    chip.type = 'button';
    chip.addEventListener('click', () => send(word));
    chips.append(chip);
  }
  const form = el('form', 'host-form');
  const input = el('textarea', 'round-input host-input');
  input.rows = 2;
  input.maxLength = 1600;
  input.placeholder = '写下你的猜测、解释或名字。Enter 发送，Shift+Enter 换行';
  input.setAttribute('aria-label', '你的回答');
  const submit = el('button', 'button pine', '发送');
  submit.type = 'submit';
  form.append(input, submit);
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    send(input.value);
  });
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      send(input.value);
    }
  });
  const note = el('p', 'host-note', '本局由 DeepSeek 主持。你的话和对局记录会发给 DeepSeek；密钥只存在这个浏览器里，服务器不保存。');
  dialog.append(header, log, error, chips, form, note);
  document.body.append(dialog);

  function bubble(role, text) {
    const item = el('div', 'host-msg ' + role);
    item.append(el('span', 'host-who', role === 'host' ? '主持' : '你'), paragraphs(text));
    return item;
  }
  function render() {
    log.replaceChildren(...session.transcript.map((m) => bubble(m.role, m.text)));
    stage.textContent = session.actLabel || '';
    log.scrollTop = log.scrollHeight;
    if (session.card) onCard?.(session.card, session);
  }
  function setBusy(value) {
    busy = value;
    submit.disabled = value;
    chips.querySelectorAll('button').forEach((b) => (b.disabled = value));
    submit.textContent = value ? '主持人在想…' : '发送';
  }
  async function send(raw) {
    const text = raw.trim();
    if (!text || busy) return;
    const key = getKey();
    error.textContent = '';
    log.append(bubble('player', text), el('div', 'host-typing', '……'));
    log.scrollTop = log.scrollHeight;
    input.value = '';
    setBusy(true);
    try {
      session = await hostRequest('api/host/sessions/' + encodeURIComponent(session.id) + '/turn', key, {
        text,
        revision: session.revision,
      });
      render();
    } catch (err) {
      render();
      input.value = text;
      error.textContent = err.message;
    } finally {
      setBusy(false);
      input.focus();
    }
  }
  dialog.addEventListener('close', () => {
    dialog.remove();
    onClose?.(session);
  });
  render();
  dialog.showModal();
  input.focus();
}
