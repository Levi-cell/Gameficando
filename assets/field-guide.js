(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const dialog = get('tour');
  const spot = dialog.querySelector('.tour-spot');
  const card = dialog.querySelector('.tour-card');
  const routes = {
    catalog: [
      ['#version', 'Choose your chronicle', 'Select C4 or Interlude first. Drops, shops and class requirements follow the selected chronicle.'],
      ['#search-form', 'Look up a name or ID', 'Enter an in-game name or a numeric ID. Use the example links to open a record directly.'],
      ['#types', 'Choose a catalog', 'Open Items for equipment and materials, NPCs for monsters and shops, or Classes for the profession tree.'],
      ['#facets', 'Narrow your results', 'Pick a category, then a subcategory when available. Use Refine results for additional filters.'],
      ['#results .record-row', 'Open a record', 'Select a result to see its details. An item’s How to obtain tab shows its documented sources for this chronicle.']
    ],
    detail: [
      ['.sheet-head', 'Check the record', 'The header identifies the record and chronicle. The links above it take you back to its catalog.'],
      ['.sheet-tabs', 'Explore the details', 'Select a tab for the information you need. Items have How to obtain, and NPCs have Spawn Points.'],
      ['.sheet-aside', 'Plan your next step', 'Use the available actions or return to your results. On an item page you can set a Hunting Journal goal.']
    ],
    journal: [
      ['#journal-title', 'Your hunting goals', 'Add an item from its record to start tracking a hunt. Goals are saved in this browser.'],
      ['#journal-list', 'Track your progress', 'Your saved items appear here. Update the quantity after a hunt to track how much you still need.'],
      ['#back-catalog', 'Return to the catalog', 'Continue exploring items, NPCs, skills, quests or classes.']
    ]
  };
  let steps = [], current = 0, opener, scrollBefore, frame;
  function dismissInvite() {
    get('tour-invite').hidden = true;
    try { sessionStorage.setItem('aden.tour.invite', 'seen'); } catch {}
  }
  try { get('tour-invite').hidden = sessionStorage.getItem('aden.tour.invite') === 'seen'; } catch {}
  function position() {
    if (!dialog.open) return;
    const target = document.querySelector(steps[current][0]);
    if (!target || !target.getClientRects().length) { dialog.close(); return; }
    const rect = target.getBoundingClientRect();
    const pad = 5, margin = 12;
    const width = document.documentElement.clientWidth, height = window.innerHeight;
    const left = Math.max(2, rect.left - pad), top = Math.max(2, rect.top - pad);
    Object.assign(spot.style, {
      left: left + 'px', top: top + 'px',
      width: Math.max(0, Math.min(width - 2, rect.right + pad) - left) + 'px',
      height: Math.max(0, Math.min(height - 2, rect.bottom + pad) - top) + 'px'
    });
    const cardHeight = card.offsetHeight, cardWidth = card.offsetWidth;
    const below = rect.bottom + margin;
    const y = below + cardHeight <= height - margin ? below
      : rect.top - margin >= cardHeight + margin ? rect.top - cardHeight - margin
      : rect.top + rect.height / 2 < height / 2 ? height - cardHeight - margin : margin;
    card.style.top = Math.max(margin, y) + 'px';
    card.style.left = Math.max(margin, Math.min(rect.left, width - cardWidth - margin)) + 'px';
  }
  function schedule() {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(position);
  }
  function show(index) {
    current = index;
    const [selector, title, copy] = steps[index];
    document.querySelector(selector).scrollIntoView({block:'center', behavior:'instant'});
    get('tour-progress').textContent = 'Quick tour · ' + (index + 1) + ' / ' + steps.length;
    get('tour-title').textContent = title;
    get('tour-copy').textContent = copy;
    get('tour-prev').disabled = index === 0;
    get('tour-next').textContent = index === steps.length - 1 ? 'Finish' : 'Next';
    position();
    schedule();
    get('tour-title').tabIndex = -1;
    get('tour-title').focus({preventScroll:true});
  }
  function start(event) {
    const section = !get('detail').hidden ? 'detail' : !get('journal').hidden ? 'journal' : 'catalog';
    steps = routes[section].filter(([selector]) => document.querySelector(selector)?.getClientRects().length);
    if (!steps.length || dialog.open) return;
    opener = event.currentTarget === get('tour-start') ? get('tour-open') : event.currentTarget;
    scrollBefore = window.scrollY;
    dismissInvite();
    dialog.showModal();
    show(0);
  }
  get('tour-open').addEventListener('click', start);
  get('tour-start').addEventListener('click', start);
  get('tour-dismiss').addEventListener('click', () => { dismissInvite(); get('tour-open').focus({preventScroll:true}); });
  get('tour-prev').addEventListener('click', () => show(current - 1));
  get('tour-next').addEventListener('click', () => current + 1 < steps.length ? show(current + 1) : dialog.close());
  get('tour-skip').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    cancelAnimationFrame(frame);
    window.scrollTo({top:scrollBefore, behavior:'instant'});
    opener?.focus({preventScroll:true});
  });
  window.addEventListener('resize', schedule);
  window.addEventListener('scroll', () => { if (dialog.open) schedule(); }, {passive:true});
  window.addEventListener('popstate', () => { if (dialog.open) dialog.close(); });
})();