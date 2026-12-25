/* prompts.sidc.ai
   Every page is plain HTML written by build.py. This adds Copy, Open in a chat,
   the Human / Agents switch, live collection filtering, wayfinder scrollspy,
   mobile menu dismissal, and opening a skill's supporting file when linked. */
(() => {
  'use strict';

  const status = document.getElementById('status');
  const say = text => {
    if (!status) return;
    status.textContent = '';
    setTimeout(() => { status.textContent = text; }, 50);
  };

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      const area = document.createElement('textarea');
      area.value = text;
      area.setAttribute('readonly', '');
      area.style.position = 'fixed';
      area.style.opacity = '0';
      document.body.append(area);
      area.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch { ok = false; }
      area.remove();
      return ok;
    }
  }

  const textOf = id => {
    const el = document.getElementById(id);
    if (!el) return '';
    return el.tagName === 'TEXTAREA' ? el.value : el.textContent;
  };

  document.querySelectorAll('[data-copy]').forEach(button => {
    button.addEventListener('click', async () => {
      const ok = await copyText(textOf(button.dataset.copy));
      const label = button.querySelector('.btn-label') || button;
      if (!button.dataset.label) button.dataset.label = label.textContent;
      label.textContent = ok ? 'Copied' : 'Copy failed';
      say(ok ? 'Copied' : 'Could not copy');
      clearTimeout(button.timer);
      button.timer = setTimeout(() => { label.textContent = button.dataset.label; }, 1600);
    });
  });

  const LONGEST = 6000;
  document.querySelectorAll('.open-in').forEach(menu => {
    const text = textOf(menu.dataset.text);
    const query = encodeURIComponent(text);
    menu.querySelectorAll('[data-chat]').forEach(link => {
      const address = link.dataset.chat;
      link.href = query.length <= LONGEST ? address + query : address.split('?')[0];
      link.addEventListener('click', () => {
        copyText(text).then(ok => say(ok ? `Copied. Opening ${link.textContent}.` : `Opening ${link.textContent}.`));
        menu.open = false;
      });
    });
  });

  // Dismiss open menus (Open in a chat + mobile site-menu) on outside click or Escape.
  document.addEventListener('click', e => {
    document.querySelectorAll('.open-in[open], .site-menu[open]').forEach(menu => {
      if (!menu.contains(e.target)) menu.open = false;
      else if (menu.classList.contains('site-menu') && e.target.closest('a')) menu.open = false;
    });
  });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    document.querySelectorAll('.open-in[open], .site-menu[open]').forEach(menu => {
      menu.open = false;
      const sum = menu.querySelector('summary');
      if (sum) sum.focus();
    });
  });

  // Human / Agents view switcher.
  const root = document.documentElement;
  const main = document.getElementById('main');
  const switcher = document.querySelector('.view-switch');
  const source = document.querySelector('link[rel="alternate"][type="text/markdown"]');
  const themeColor = document.querySelector('meta[name="theme-color"]');
  const paperColor = themeColor ? themeColor.content : '';
  const isAgents = () => root.dataset.view === 'agents';
  let agentView = null;
  let markdown = null;

  const LINK = /\[([^\]\n]*)\]\(([^)\s]+)\)/g;
  function inline(parent, text) {
    let last = 0;
    for (const m of text.matchAll(LINK)) {
      const url = document.createElement('span');
      url.className = 'md-url';
      url.textContent = `(${m[2]})`;
      parent.append(text.slice(last, m.index), `[${m[1]}]`, url);
      last = m.index + m[0].length;
    }
    parent.append(text.slice(last));
  }

  function paint(pre, text) {
    const lines = text.replace(/\n$/, '').split('\n');
    let front = lines[0] === '---';
    let fence = false;
    lines.forEach((line, i) => {
      const el = document.createElement('span');
      if (front) {
        el.className = 'md-meta';
        el.textContent = line;
        if (i > 0 && line === '---') front = false;
      } else if (/^\s*(```|~~~)/.test(line) || fence) {
        if (/^\s*(```|~~~)/.test(line)) fence = !fence;
        el.className = 'md-code';
        el.textContent = line;
      } else if (/^#{1,6}\s/.test(line)) {
        el.className = 'md-h';
        inline(el, line);
      } else {
        const m = line.match(/^(\s*)([-*+]|\d+[.)]|>)(\s+)(.*)$/);
        if (m) {
          const mark = document.createElement('span');
          mark.className = 'md-mark';
          mark.textContent = m[2];
          el.append(m[1], mark, m[3]);
          inline(el, m[4]);
        } else {
          inline(el, line);
        }
      }
      pre.append(el);
      if (i < lines.length - 1) pre.append('\n');
    });
  }

  function buildAgentView() {
    const address = source.getAttribute('href');
    agentView = document.createElement('section');
    agentView.className = 'agent-view';
    agentView.setAttribute('aria-label', 'Agents view');

    const head = document.createElement('div');
    head.className = 'agent-head';
    const label = document.createElement('p');
    label.className = 'agent-label';
    const file = document.createElement('a');
    file.href = address;
    file.textContent = address;
    label.append('What agents read here: ', file);
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'btn btn-small btn-primary';
    copy.textContent = 'Copy';
    const raw = document.createElement('a');
    raw.className = 'btn btn-small';
    raw.href = address;
    raw.textContent = 'Raw';
    head.append(label, copy, raw);

    const pre = document.createElement('pre');
    pre.className = 'agent-md';
    pre.textContent = 'Loading';
    agentView.append(head, pre);
    main.append(agentView);

    fetch(file.href)
      .then(r => { if (!r.ok) throw new Error(String(r.status)); return r.text(); })
      .then(text => { markdown = text; pre.textContent = ''; paint(pre, text); })
      .catch(() => { pre.textContent = 'The Markdown did not load. Raw opens the file itself.'; });

    copy.addEventListener('click', async () => {
      if (markdown === null) return;
      const ok = await copyText(markdown);
      copy.textContent = ok ? 'Copied' : 'Copy failed';
      say(ok ? 'Copied' : 'Could not copy');
      clearTimeout(copy.timer);
      copy.timer = setTimeout(() => { copy.textContent = 'Copy'; }, 1600);
    });
  }

  function setView(view, remember) {
    const agents = view === 'agents';
    if (agents && !agentView) buildAgentView();
    if (agents) root.dataset.view = 'agents';
    else delete root.dataset.view;
    if (switcher) {
      switcher.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.view === view)));
    }
    if (themeColor) themeColor.content = agents ? '#121917' : paperColor;
    if (remember) {
      try { sessionStorage.setItem('prompts-view', view); } catch { /* storage off */ }
    }
  }

  if (switcher && source && main) {
    // If arriving via an anchor (#skills, #prompts, #file-...), ensure human view is visible.
    if (location.hash.length > 1 && isAgents()) {
      setView('human', true);
    }
    switcher.addEventListener('click', e => {
      const button = e.target.closest('button[data-view]');
      if (!button || (isAgents() ? 'agents' : 'human') === button.dataset.view) return;
      setView(button.dataset.view, true);
      window.scrollTo({ top: 0, behavior: 'instant' });
      say(isAgents() ? 'Now showing the Agents view' : 'Now showing the Human view');
    });
    // Any anchor link targeting a section on this site switches back to Human view (including cross-page ../#skills).
    document.addEventListener('click', e => {
      const link = e.target.closest('a[href*="#"]');
      if (!link || !isAgents() || link.closest('.agent-view')) return;
      if (link.origin === location.origin && link.hash.length > 1) {
        setView('human', true);
      }
    });
    switcher.hidden = false;
    setView(isAgents() ? 'agents' : 'human', false);
  } else if (isAgents()) {
    delete root.dataset.view;
  }

  // Open a skill's supporting file (#file-...) when linked.
  function openTarget() {
    let id = location.hash.slice(1);
    try { id = decodeURIComponent(id); } catch { return; }
    const target = id && document.getElementById(id);
    if (target && isAgents() && switcher && source) setView('human', true);
    if (target && target.tagName === 'DETAILS') {
      target.open = true;
      target.scrollIntoView({ block: 'start' });
    }
  }
  window.addEventListener('hashchange', openTarget);
  openTarget();

  // Instant collection filter on the main page.
  const filterInput = document.getElementById('filter-input');
  const filterCount = document.getElementById('filter-count');
  const filterEmpty = document.getElementById('filter-empty');
  if (filterInput) {
    const allRows = Array.from(document.querySelectorAll('.row[data-search]'));
    const buckets = Array.from(document.querySelectorAll('.group, .move'));
    const sections = Array.from(document.querySelectorAll('.catalog-body > .section'));
    const defaultLabel = filterCount ? filterCount.textContent : '';

    const applyFilter = () => {
      const terms = filterInput.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      if (!terms.length) {
        allRows.forEach(r => { r.hidden = false; });
        buckets.forEach(b => { b.hidden = false; });
        sections.forEach(s => { s.hidden = false; });
        if (filterEmpty) filterEmpty.hidden = true;
        if (filterCount) filterCount.textContent = defaultLabel;
        return;
      }
      let shown = 0;
      allRows.forEach(r => {
        const hay = r.dataset.search || '';
        const match = terms.every(t => hay.includes(t));
        r.hidden = !match;
        if (match) shown++;
      });
      buckets.forEach(b => {
        b.hidden = !b.querySelector('.row:not([hidden])');
      });
      sections.forEach(s => {
        s.hidden = !s.querySelector('.row:not([hidden])');
      });
      if (filterEmpty) filterEmpty.hidden = shown > 0;
      if (filterCount) filterCount.textContent = `${shown} of ${allRows.length} matching`;
    };

    filterInput.addEventListener('input', applyFilter);
    filterInput.addEventListener('keydown', e => {
      if (e.key === 'Escape' && filterInput.value) {
        filterInput.value = '';
        applyFilter();
        e.stopPropagation();
      }
    });
    document.addEventListener('keydown', e => {
      if (e.key === '/' && document.activeElement !== filterInput && !/^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName || '')) {
        e.preventDefault();
        filterInput.focus();
      }
    });
  }

  // Scrollspy for the wayfinder rail on desktop.
  const wayLinks = Array.from(document.querySelectorAll('.wayfinder-list a[href^="#"]'));
  if (wayLinks.length && 'IntersectionObserver' in window) {
    const byId = new Map(wayLinks.map(a => [a.getAttribute('href').slice(1), a]));
    const obs = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        const link = byId.get(entry.target.id);
        if (!link) return;
        wayLinks.forEach(a => a.classList.toggle('is-active', a === link));
      });
    }, { rootMargin: '-18% 0px -70% 0px' });
    byId.forEach((_, id) => {
      const el = document.getElementById(id);
      if (el) obs.observe(el);
    });
  }

  // Local preview convenience: route sidc.ai nav links to localhost:3000 when running locally.
  if (location.hostname === 'localhost' || location.hostname === '127.0.0.1') {
    const localHome = `${location.protocol}//${location.hostname}:3000`;
    document.querySelectorAll('a[href^="https://sidc.ai"]').forEach(a => {
      if (a.hasAttribute('data-chat')) return;
      a.href = a.getAttribute('href').replace('https://sidc.ai', localHome);
    });
  }
})();
