(() => {
  'use strict';
  const link = document.getElementById('account-link');
  if (link) {
    if (!['http:', 'https:'].includes(location.protocol)) return;
    const refresh = async () => {
      try {
        const response = await fetch('/accounts/session/', {
          headers: {Accept: 'application/json'}, cache: 'no-store', credentials: 'same-origin'
        });
        if (!response.ok || !response.headers.get('Content-Type')?.includes('application/json')) return;
        const {authenticated} = await response.json();
        if (typeof authenticated !== 'boolean') return;
        link.querySelector('span').textContent = authenticated ? 'My account' : 'Sign in';
        link.href = authenticated ? '/accounts/' : '/accounts/login/';
        link.hidden = false;
      } catch {
        // The library also runs from static hosting without an account server.
      }
    };
    const setReturn = () => {
      const url = new URL(link.href);
      url.searchParams.set('next', '/' + location.search + location.hash);
      link.href = url.href;
    };
    link.addEventListener('click', setReturn);
    link.addEventListener('pointerdown', setReturn);
    link.addEventListener('focus', setReturn);
    window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
    refresh();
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
