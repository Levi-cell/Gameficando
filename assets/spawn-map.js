(() => {
  'use strict';

  function element(name, className, text) {
    const node = document.createElement(name);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function button(label, handler, symbol = label) {
    const node = element('button', 'spawn-map-button', symbol);
    node.type = 'button';
    node.setAttribute('aria-label', label);
    node.title = label;
    node.addEventListener('click', handler);
    return node;
  }

  // The catalog replaces complete panels when a URL changes.
  class SpawnViewport extends HTMLElement {
    connectedCallback() {
      this.observer = new ResizeObserver(() => this.onSize?.());
      this.observer.observe(this);
    }
    disconnectedCallback() {
      this.observer?.disconnect();
    }
  }
  if (!customElements.get('aden-spawn-viewport')) customElements.define('aden-spawn-viewport', SpawnViewport);

  function readCoord(value) {
    return (typeof value === 'number' || typeof value === 'string' && value.trim() !== '') &&
      Number.isFinite(Number(value)) ? Number(value) : null;
  }

  function loadPoints(record, map) {
    return (record.coords || []).map((coord, index) => {
      const [x, y, z] = (Array.isArray(coord) ? coord : [coord?.x, coord?.y, coord?.z]).map(readCoord);
      const point = {number: index + 1, x, y, z, position: null};
      if (map && x != null && y != null && x >= map.minX && x <= map.maxX && y >= map.minY && y <= map.maxY) {
        point.position = {
          x: (x - map.minX) * map.width / (map.maxX - map.minX),
          y: (y - map.minY) * map.height / (map.maxY - map.minY)
        };
      }
      return point;
    });
  }

  function labelPoint(point) {
    return 'Point ' + point.number + ' · X ' + (point.x ?? '—') +
      ' · Y ' + (point.y ?? '—') + ' · Z ' + (point.z ?? '—');
  }

  function coordinateList(points, onLocate) {
    const details = element('details', 'spawn-map-coordinates');
    details.append(element('summary', '', 'Coordinates (' + points.length + ')'));
    const scroll = element('div', 'spawn-coordinate-scroll');
    scroll.tabIndex = 0;
    scroll.setAttribute('role', 'region');
    scroll.setAttribute('aria-label', 'Spawn coordinates');
    const table = element('table');
    const header = table.createTHead().insertRow();
    for (const title of ['Point', 'X', 'Y', 'Z']) {
      const th = element('th', '', title);
      th.scope = 'col';
      header.append(th);
    }
    const body = table.createTBody();
    for (const point of points) {
      const row = body.insertRow();
      const th = element('th');
      th.scope = 'row';
      if (point.position) {
        const locate = button('Locate point ' + point.number, () => onLocate(point), '#' + point.number);
        th.append(locate);
      } else {
        th.textContent = '#' + point.number;
      }
      row.append(th);
      for (const value of [point.x, point.y, point.z]) row.insertCell().textContent = value ?? '—';
      point.row = row;
    }
    scroll.append(table);
    details.append(scroll);
    return details;
  }

  function render(record, version) {
    const root = element('section', 'spawn-map-section');
    root.append(element('h2', '', 'Spawn Points'));
    const map = window.AdenWorldMaps?.[version];
    const points = loadPoints(record, map);
    if (!points.length) {
      root.append(element('p', 'statusline', 'No spawn points are recorded for this NPC in this chronicle.'));
      return root;
    }
    const mapped = points.filter(point => point.position);
    if (!mapped.length) {
      const message = map ? 'These coordinates are outside the mapped world or have no map position.' :
        'The world map is unavailable for this chronicle.';
      root.append(element('p', 'statusline', message), coordinateList(points));
      return root;
    }

    const figure = element('figure', 'spawn-map-figure');
    const toolbar = element('div', 'spawn-map-toolbar');
    const legend = element('div', 'spawn-map-key',
      mapped.length + (mapped.length === 1 ? ' spawn point' : ' spawn points'));
    const controls = element('div', 'spawn-map-controls');
    const viewport = element('aden-spawn-viewport', 'spawn-map-viewport');
    viewport.tabIndex = 0;
    viewport.setAttribute('role', 'group');
    viewport.setAttribute('aria-label', 'Spawn map for ' + (record.name || 'this NPC'));
    viewport.setAttribute('aria-description', 'Use the arrow keys to pan, plus and minus to zoom, Home to fit spawns, or End to see the world.');
    const img = element('img', 'spawn-map-image');
    img.alt = 'World map of Aden and Elmore';
    img.draggable = false;
    const svgNS = 'http://www.w3.org/2000/svg';
    const overlay = document.createElementNS(svgNS, 'svg');
    overlay.setAttribute('class', 'spawn-map-overlay');
    overlay.setAttribute('aria-hidden', 'true');

    const bounds = {left: Infinity, right: -Infinity, top: Infinity, bottom: -Infinity};
    for (const point of mapped) {
      const {x, y} = point.position;
      bounds.left = Math.min(bounds.left, x);
      bounds.right = Math.max(bounds.right, x);
      bounds.top = Math.min(bounds.top, y);
      bounds.bottom = Math.max(bounds.bottom, y);
      point.dot = document.createElementNS(svgNS, 'circle');
      point.dot.setAttribute('class', 'spawn-map-dot');
      point.dot.setAttribute('r', '4');
      point.dot.setAttribute('data-spawn', point.number);
      const title = document.createElementNS(svgNS, 'title');
      title.textContent = labelPoint(point);
      point.dot.append(title);
      overlay.append(point.dot);
    }
    const ring = document.createElementNS(svgNS, 'circle');
    ring.setAttribute('class', 'spawn-map-focus-ring');
    ring.setAttribute('r', '9');
    ring.setAttribute('visibility', 'hidden');
    overlay.append(ring);

    const readout = element('figcaption', 'spawn-map-readout', 'Select a red point to see its coordinates.');
    readout.setAttribute('aria-live', 'polite');
    const minZoom = 1, maxZoom = 32;
    let view = 'spawns', zoom = 1, scale = 1, cx = map.width / 2, cy = map.height / 2;
    let vw = 0, vh = 0, left = 0, top = 0, selected = null, drag = null;
    const clamp = (value, min, max) => Math.min(max, Math.max(value, min));
    const plus = button('Zoom in', () => zoomAt(1.6), '+');
    const minus = button('Zoom out', () => zoomAt(1 / 1.6), '−');
    const fit = button('Fit spawns', () => setView('spawns'));
    const world = button('World map', () => setView('world'));

    function paint() {
      if (!vw || !vh) return;
      const base = Math.min(vw / map.width, vh / map.height);
      if (view === 'spawns') {
        const fitScale = Math.min(vw * 0.82 / Math.max(1, bounds.right - bounds.left),
          vh * 0.80 / Math.max(1, bounds.bottom - bounds.top));
        zoom = clamp(fitScale / base, minZoom, 10);
        cx = (bounds.left + bounds.right) / 2;
        cy = (bounds.top + bounds.bottom) / 2;
      } else if (view === 'world') {
        zoom = 1;
        cx = map.width / 2;
        cy = map.height / 2;
      }
      scale = base * zoom;
      const halfX = Math.min(vw / (2 * scale), map.width / 2);
      const halfY = Math.min(vh / (2 * scale), map.height / 2);
      cx = clamp(cx, halfX, map.width - halfX);
      cy = clamp(cy, halfY, map.height - halfY);
      left = vw / 2 - cx * scale;
      top = vh / 2 - cy * scale;
      img.style.width = map.width * scale + 'px';
      img.style.height = map.height * scale + 'px';
      img.style.transform = 'translate(' + left + 'px,' + top + 'px)';
      for (const point of mapped) {
        const px = left + point.position.x * scale, py = top + point.position.y * scale;
        point.dot.setAttribute('cx', px);
        point.dot.setAttribute('cy', py);
        if (point === selected) {
          ring.setAttribute('cx', px);
          ring.setAttribute('cy', py);
        }
      }
      plus.disabled = zoom >= maxZoom;
      minus.disabled = zoom <= minZoom;
      fit.setAttribute('aria-pressed', String(view === 'spawns'));
      world.setAttribute('aria-pressed', String(view === 'world'));
    }

    function setView(mode) {
      view = mode;
      paint();
    }

    function zoomAt(factor, atX = vw / 2, atY = vh / 2) {
      const next = clamp(zoom * factor, minZoom, maxZoom);
      if (next === zoom || !vw || !vh) return;
      const nextScale = scale * next / zoom;
      cx += (atX - vw / 2) * (1 / scale - 1 / nextScale);
      cy += (atY - vh / 2) * (1 / scale - 1 / nextScale);
      zoom = next;
      setView('manual');
    }

    function selectPoint(point, locate) {
      if (selected) {
        selected.dot.classList.remove('selected');
        selected.row?.classList.remove('selected');
      }
      selected = point;
      point.dot.classList.add('selected');
      point.row?.classList.add('selected');
      ring.setAttribute('visibility', 'visible');
      readout.textContent = labelPoint(point);
      if (locate && !viewport.hidden) {
        cx = point.position.x;
        cy = point.position.y;
        zoom = Math.max(zoom, 5);
        viewport.focus();
        setView('manual');
      } else paint();
    }

    viewport.onSize = () => {
      vw = viewport.clientWidth;
      vh = viewport.clientHeight;
      paint();
    };
    viewport.addEventListener('pointerdown', e => {
      if (!e.isPrimary || e.button !== 0) return;
      drag = {id: e.pointerId, x: e.clientX, y: e.clientY, cx, cy, moved: false};
      viewport.setPointerCapture(e.pointerId);
    });
    viewport.addEventListener('pointermove', e => {
      if (drag?.id !== e.pointerId) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 4) return;
      drag.moved = true;
      viewport.classList.add('dragging');
      cx = drag.cx - dx / scale;
      cy = drag.cy - dy / scale;
      setView('manual');
    });
    function endDrag() {
      drag = null;
      viewport.classList.remove('dragging');
    }
    viewport.addEventListener('pointerup', e => {
      if (drag?.id !== e.pointerId) return;
      if (!drag.moved) {
        const rect = viewport.getBoundingClientRect();
        const x = e.clientX - rect.left, y = e.clientY - rect.top;
        let best = null, distance = 13;
        for (const point of mapped) {
          const d = Math.hypot(x - (left + point.position.x * scale), y - (top + point.position.y * scale));
          if (d < distance) { distance = d; best = point; }
        }
        if (best) selectPoint(best, false);
      }
      endDrag();
    });
    viewport.addEventListener('pointercancel', endDrag);
    viewport.addEventListener('lostpointercapture', endDrag);
    viewport.addEventListener('dblclick', e => {
      const rect = viewport.getBoundingClientRect();
      zoomAt(1.6, e.clientX - rect.left, e.clientY - rect.top);
    });
    viewport.addEventListener('wheel', e => {
      if (!e.ctrlKey && document.activeElement !== viewport) return;
      e.preventDefault();
      const rect = viewport.getBoundingClientRect();
      const units = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? vh : 1;
      const factor = Math.exp(-clamp(e.deltaY * units, -320, 320) / 350);
      zoomAt(factor, e.clientX - rect.left, e.clientY - rect.top);
    }, {passive: false});
    viewport.addEventListener('keydown', e => {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      const step = (e.shiftKey ? 150 : 56) / scale;
      switch (e.key) {
        case 'ArrowLeft': cx -= step; break;
        case 'ArrowRight': cx += step; break;
        case 'ArrowUp': cy -= step; break;
        case 'ArrowDown': cy += step; break;
        case '+': case '=': e.preventDefault(); zoomAt(1.6); return;
        case '-': e.preventDefault(); zoomAt(1 / 1.6); return;
        case 'Home': e.preventDefault(); setView('spawns'); return;
        case 'End': e.preventDefault(); setView('world'); return;
        default: return;
      }
      e.preventDefault();
      setView('manual');
    });

    const table = coordinateList(points, point => selectPoint(point, true));
    img.addEventListener('error', () => {
      viewport.hidden = true;
      controls.hidden = true;
      legend.hidden = true;
      readout.textContent = 'The world map could not be loaded. The recorded coordinates are listed below.';
      table.open = true;
      for (const locator of table.querySelectorAll('button')) locator.disabled = true;
    });
    img.src = map.src;
    viewport.append(img, overlay);
    controls.append(minus, plus, fit, world);
    toolbar.append(legend, controls);
    figure.append(toolbar, viewport, readout);
    root.append(figure);
    const unplaced = points.length - mapped.length;
    if (unplaced) {
      root.append(element('p', 'statusline',
        unplaced === 1 ? 'One additional coordinate has no position on this map.' :
          unplaced + ' additional coordinates have no position on this map.'));
    }
    root.append(table);
    return root;
  }

  window.AdenSpawnMap = {render};
})();
