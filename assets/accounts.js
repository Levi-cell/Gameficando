(() => {
  'use strict';
  const link = document.getElementById('account-link');
  if (link) {
    // Server authorization protects every request. Revalidate open tabs on
    // return, including pages restored from the browser's back/forward cache.
    const refresh = async () => {
      try {
        const response = await fetch('/accounts/session/', {
          headers: {Accept: 'application/json'}, cache: 'no-store', credentials: 'same-origin'
        });
        if (response.ok && (await response.json()).authenticated === true) {
          document.documentElement.style.visibility = '';
          return;
        }
      } catch {
        // A restored page must stay hidden until the server confirms access.
      }
      location.replace('/accounts/login/');
    };
    const setReturn = () => {
      const url = new URL(link.href);
      url.searchParams.set('next', '/' + location.search + location.hash);
      link.href = url.href;
    };
    link.addEventListener('click', setReturn);
    link.addEventListener('pointerdown', setReturn);
    link.addEventListener('focus', setReturn);
    const hide = () => { document.documentElement.style.visibility = 'hidden'; };
    window.addEventListener('pagehide', hide);
    window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) hide();
      else refresh();
    });
    return;
  }

  for (const button of document.querySelectorAll('.reveal')) {
    const field = document.getElementById(button.getAttribute('aria-controls'));
    button.hidden = false;
    button.addEventListener('click', () => {
      const show = field.type === 'password';
      field.type = show ? 'text' : 'password';
      button.setAttribute('aria-pressed', String(show));
      button.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    });
  }
  for (const button of document.querySelectorAll('[data-busy]:enabled')) {
    const original = [...button.childNodes];
    button.form.addEventListener('submit', () => {
      button.disabled = true;
      button.textContent = button.dataset.busy;
    });
    window.addEventListener('pageshow', () => {
      button.disabled = false;
      button.replaceChildren(...original);
    });
  }
})();
