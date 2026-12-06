const shapes = {
  compass: '<circle cx="12" cy="12" r="9"/><path d="m15.9 8.1-2.4 5.4-5.4 2.4 2.4-5.4z"/>',
  library: '<path d="M4 4h4v16H4zM10 4h3v16h-3zM15.3 6l3.1-.8 3.4 13.7-3.1.8z"/>',
  journal: '<path d="M6 3h13v18H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M8 3v18m3-13h5m-5 4h4"/>',
  sliders:
    '<path d="M3 7h4m4 0h10M3 17h11m4 0h3"/><circle cx="9" cy="7" r="2"/><circle cx="16" cy="17" r="2"/>',
  map: '<path d="m3 5 6-2 6 3 6-2v15l-6 2-6-3-6 2zM9 3v15m6-12v15"/>',
  sail: '<path d="M12 2v14H4zm3 3 5 11h-5zM2.5 18h19l-3 3h-13z"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  'up-right': '<path d="M6 18 18 6M6 6h12v12"/>',
  'book-open':
    '<path d="M3 4.5c3.5-.8 6.4-.2 9 2 2.6-2.2 5.5-2.8 9-2v14c-3.6-.9-6.5-.2-9 2-2.5-2.2-5.4-2.9-9-2zM12 6.5v14"/>',
  left: '<path d="m14.5 5-7 7 7 7"/>',
  right: '<path d="m9.5 5 7 7-7 7"/>',
  feather:
    '<path d="m3 21 12-12m-9 9c-.5-4.7 2.6-10.9 7.5-14.3 6-4 9.2 1 5.5 6.3-3.4 4.9-8 7.9-13 8Zm1-5h4m1-5v3"/>',
  filter: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
  route:
    '<circle cx="5" cy="17" r="2"/><path d="M7 17h8a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h8"/><path d="m15 2 4 3-4 3"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  x: '<path d="m6 6 12 12M18 6 6 18"/>',
  check: '<path d="m4.5 12 5 5L20 6.5"/>',
  general: '<path d="m3 11 3 1 5-8 3 1-1 7 7-2 1 3-8 5-1 3-3-4-4-1z"/>',
  physics:
    '<circle cx="12" cy="12" r="1.3"/><ellipse cx="12" cy="12" rx="10" ry="4"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(120 12 12)"/>',
  math: '<path d="m12 4-8 16m8-16 8 16M7 14a8 8 0 0 0 10 0"/><circle cx="12" cy="4" r="2"/>',
  chemistry:
    '<path d="M9 3h6m-5 0v6l-6.7 10.1A1.3 1.3 0 0 0 4.4 21h15.2a1.3 1.3 0 0 0 1.1-1.9L14 9V3M8 14h8"/><path d="M9 17h.1m4 1h.1"/>',
  biology: '<path d="M20 3C9 3 4 7 5 13c1 6 10 7 13 0 1-3 1-7 2-10Z"/><path d="M3 21c2-6 6-9 12-13"/>',
  pin: '<path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0Z"/><circle cx="12" cy="10" r="2"/>',
  chat: '<path d="M3 5h18v12H9l-5 4v-4H3z"/><path d="M7 9h10m-10 4h6"/>',
  leaf: '<path d="M19 3C10 3 3 7 5 14c2 6 10 5 12-1 2-4 2-7 2-10ZM4 21c1-5 5-9 10-12"/>',
  flag: '<path d="M5 21V4c5-4 9 4 14 0v10c-5 4-9-4-14 0"/>',
};
export function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('class', 'ico');
  svg.setAttribute('aria-hidden', 'true');
  svg.innerHTML = shapes[name] || shapes.compass;
  return svg;
}
export function fillIcons(root = document) {
  for (const placeholder of root.querySelectorAll('i[data-icon]'))
    placeholder.replaceWith(icon(placeholder.dataset.icon));
}
