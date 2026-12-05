/* prompts.sidc.ai
   The index is plain HTML written by build.py. This file filters it, and opens one
   skill or prompt at a time from the data block at the end of the page.
   Addresses: #skill-<name> opens a skill, #<file name> a prompt, #skills and #prompts
   are the two sections. Old skill names (see SKILL_FOLDS in build.py) still work. */
(() => {
  'use strict';

  const $ = id => document.getElementById(id);
  const data = JSON.parse($('page-data').textContent);
  const items = data.items;
  const byId = new Map(items.map(item => [item.id, item]));
  const SECTIONS = ['skills', 'prompts'];
  const MODE_LABELS = { chat: 'Chat', interview: 'Interview', agent: 'Agent' };
  const pageTitle = document.title;
  const fmt = n => Number(n).toLocaleString('en-US');

  // Announces copies and other changes that a screen reader would otherwise miss.
  const announcer = document.createElement('p');
  announcer.className = 'visually-hidden';
  announcer.setAttribute('role', 'status');
  document.body.append(announcer);
  const announce = text => { announcer.textContent = ''; setTimeout(() => { announcer.textContent = text; }, 50); };

  // Jumps without the smooth scroll, for links that open the page or change the view.
  function jumpTo(target) {
    const root = document.documentElement;
    root.style.scrollBehavior = 'auto';
    // Lay out the new content first, or the scroll is measured against the old page.
    void root.scrollHeight;
    if (typeof target === 'number') window.scrollTo(0, target);
    else target.scrollIntoView({ block: 'start' });
    root.style.scrollBehavior = '';
  }

  // ── Index: search and filters ──

  const search = $('q');
  const groupFilter = $('group-filter');
  const levelChips = $('level-chips');
  const count = $('count');
  const emptyState = $('empty-state');
  const cards = [...document.querySelectorAll('#index-view .card')];
  let level = 'all';

  const normalize = text => (text || '').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/\s+/g, ' ');

  // Search reads everything an item holds: its text, its tags, and a skill's other files.
  const haystack = new Map(cards.map(card => {
    const item = byId.get(card.dataset.id);
    const parts = item
      ? [item.title, item.question, item.group, item.groupLabel, item.level, item.mode, item.description,
         (item.tags || []).join(' '), item.content, ...(item.files || []).map(f => `${f.path} ${f.content}`)]
      : [card.textContent];
    return [card, normalize(parts.join(' '))];
  }));

  function applyFilters() {
    const terms = normalize(search.value).trim().split(' ').filter(Boolean);
    const group = groupFilter.value;
    let shown = 0;
    cards.forEach(card => {
      const text = haystack.get(card);
      const match = terms.every(term => text.includes(term))
        && (group === 'all' || card.dataset.group === group)
        // Levels belong to prompts. Choosing one leaves the skills in view.
        && (level === 'all' || card.dataset.kind === 'skill' || card.dataset.level === level);
      card.hidden = !match;
      if (match) shown++;
    });
    document.querySelectorAll('#index-view .group, #index-view .move').forEach(block => {
      block.hidden = !block.querySelector('.card:not([hidden])');
    });
    SECTIONS.forEach(id => { $(id).hidden = !$(id).querySelector('.card:not([hidden])'); });
    emptyState.hidden = shown > 0;
    count.textContent = `${shown} of ${cards.length} shown`;
  }

  function setLevel(value) {
    level = value;
    levelChips.querySelectorAll('.chip').forEach(chip => chip.setAttribute('aria-pressed', String(chip.dataset.level === value)));
  }

  function clearFilters() {
    search.value = '';
    groupFilter.value = 'all';
    setLevel('all');
    applyFilters();
  }

  search.addEventListener('input', applyFilters);
  groupFilter.addEventListener('change', applyFilters);
  levelChips.addEventListener('click', e => {
    const chip = e.target.closest('.chip');
    if (!chip) return;
    setLevel(chip.dataset.level);
    applyFilters();
  });
  $('clear-filters').addEventListener('click', () => { clearFilters(); search.focus(); });

  // A link to a section always lands, even when a filter or a search hides that section.
  document.addEventListener('click', e => {
    const link = e.target.closest('a[href="#skills"], a[href="#prompts"]');
    if (link && $(link.getAttribute('href').slice(1)).hidden) clearFilters();
  });

  // ── Copy ──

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

  function setLabel(button, text) {
    clearTimeout(button.copyTimer);
    button.classList.remove('is-copied');
    button.dataset.label = text;
    button.querySelector('.btn-label').textContent = text;
  }

  async function copyFrom(button, text, what) {
    const ok = await copyText(text);
    const label = button.querySelector('.btn-label');
    if (!button.dataset.label) button.dataset.label = label.textContent;
    clearTimeout(button.copyTimer);
    label.textContent = ok ? 'Copied' : 'Copy failed';
    button.classList.toggle('is-copied', ok);
    announce(ok ? `${what} copied` : `Could not copy the ${what.toLowerCase()}`);
    button.copyTimer = setTimeout(() => {
      label.textContent = button.dataset.label;
      button.classList.remove('is-copied');
    }, 1600);
  }

  const installButton = document.querySelector('[data-copy="install"]');
  installButton.addEventListener('click', () => copyFrom(installButton, data.install, 'Install line'));

  // ── One item ──

  const indexView = $('index-view');
  const detailView = $('detail-view');
  const d = {
    kicker: $('d-kicker'), title: $('d-title'), question: $('d-question'), meta: $('d-meta'),
    tags: $('d-tags'), install: $('d-install'), installZip: $('d-install-zip'), body: $('d-body'),
    files: $('d-files'), toc: $('d-toc'), editorWrap: $('d-editor'), editor: $('editor')
  };
  const act = {
    copy: $('act-copy'), edit: $('act-edit'), reset: $('act-reset'), chatgpt: $('act-chatgpt'),
    claude: $('act-claude'), gemini: $('act-gemini'), download: $('act-download'), link: $('act-link'),
    source: $('act-source')
  };
  let active = null;
  let indexScroll = 0;

  function renderMarkdown(markdown) {
    if (window.marked) return window.marked.parse(markdown, { gfm: true });
    // The Markdown library comes from a CDN. Without it, show the text as it is.
    const pre = document.createElement('pre');
    pre.textContent = markdown;
    return pre.outerHTML;
  }

  // The page shows the title above the text, so the text's own '# Title' line is dropped.
  const withoutTitle = markdown => markdown.replace(/^\s*#\s+[^\n]*\n+/, '');

  function slugify(text, used) {
    const base = 'h-' + (normalize(text).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'section');
    let id = base;
    for (let n = 2; used.has(id); n++) id = `${base}-${n}`;
    used.add(id);
    return id;
  }

  // Headings get ids for the contents list, tables a frame that can scroll sideways, outside links a new tab.
  // `shift` moves headings down, so a file shown under "Files in this skill" (an h2) starts at h3.
  function prepare(container, used, shift = 0) {
    if (shift) {
      container.querySelectorAll('h1, h2, h3, h4').forEach(h => {
        const moved = document.createElement(`h${Math.min(6, Number(h.tagName[1]) + shift)}`);
        moved.innerHTML = h.innerHTML;
        h.replaceWith(moved);
      });
    }
    container.querySelectorAll('table').forEach(table => {
      const frame = document.createElement('div');
      frame.className = 'table-wrap';
      table.replaceWith(frame);
      frame.append(table);
    });
    container.querySelectorAll('h2, h3').forEach(h => { h.id = slugify(h.textContent, used); });
    container.querySelectorAll('a[href^="http"]').forEach(a => { a.target = '_blank'; a.rel = 'noopener'; });
  }

  function renderFiles(item, used) {
    const files = item.files || [];
    d.files.replaceChildren();
    d.files.hidden = !files.length;
    if (!files.length) return;
    const heading = document.createElement('h2');
    heading.textContent = 'Files in this skill';
    heading.id = slugify(heading.textContent, used);
    const note = document.createElement('p');
    note.className = 'files-note';
    note.innerHTML = 'Keep these beside <code>SKILL.md</code>, at the same paths. The zip has them all.';
    d.files.append(heading, note);
    files.forEach(file => {
      const panel = document.createElement('details');
      panel.className = 'file-panel';
      panel.dataset.path = file.path;
      const summary = document.createElement('summary');
      const name = document.createElement('code');
      name.textContent = file.path;
      const raw = document.createElement('a');
      raw.className = 'file-raw';
      raw.href = `skills/${item.slug}/${file.path}`;
      raw.target = '_blank';
      raw.rel = 'noopener';
      raw.textContent = 'Raw';
      raw.setAttribute('aria-label', `${file.path}, raw file`);
      summary.append(name, raw);
      const body = document.createElement('div');
      body.className = 'file-panel-body';
      if (file.path.endsWith('.md')) {
        body.innerHTML = renderMarkdown(file.content);
        prepare(body, used, 2);
      } else {
        const pre = document.createElement('pre');
        const code = document.createElement('code');
        code.textContent = file.content || 'Not a text file. It is in the zip.';
        pre.append(code);
        body.append(pre);
      }
      panel.append(summary, body);
      d.files.append(panel);
    });
  }

  const filePanel = path => [...d.files.querySelectorAll('.file-panel')].find(p => p.dataset.path === path);

  // A link from the skill's text to one of its own files opens that file below, instead of leaving the page.
  d.body.addEventListener('click', e => {
    const link = e.target.closest('a[href]');
    if (!link || !active || active.kind !== 'skill' || e.metaKey || e.ctrlKey || e.shiftKey) return;
    const prefix = `skills/${active.slug}/`;
    const href = link.getAttribute('href');
    const panel = href.startsWith(prefix) && filePanel(href.slice(prefix.length));
    if (!panel) return;
    e.preventDefault();
    panel.open = true;
    jumpTo(panel);
    panel.querySelector('summary').focus({ preventScroll: true });
  });

  function buildToc() {
    const list = d.toc.querySelector('ol');
    list.replaceChildren();
    const headings = [...d.body.querySelectorAll('h2, h3'), ...d.files.querySelectorAll(':scope > h2')];
    headings.forEach(h => {
      const li = document.createElement('li');
      if (h.tagName === 'H3') li.className = 'toc-sub';
      const a = document.createElement('a');
      a.href = `#${h.id}`;
      a.textContent = h.textContent;
      // The address bar keeps the item's own address; the contents only scroll.
      a.addEventListener('click', e => { e.preventDefault(); h.scrollIntoView({ block: 'start' }); });
      li.append(a);
      list.append(li);
    });
    d.toc.hidden = headings.length < 2;
  }

  function setPager(link, item) {
    link.hidden = !item;
    if (!item) return;
    link.href = `#${item.id}`;
    link.querySelector('.pager-title').textContent = item.kind === 'prompt' ? `#${item.number} ${item.title}` : item.title;
  }

  function markScrollingTables() {
    requestAnimationFrame(() => {
      detailView.querySelectorAll('.table-wrap').forEach(frame => {
        if (frame.scrollWidth <= frame.clientWidth + 1) return;
        frame.tabIndex = 0;
        frame.setAttribute('role', 'region');
        frame.setAttribute('aria-label', 'Table, scrolls sideways');
      });
    });
  }

  const currentText = () => (active.kind === 'prompt' ? d.editor.value : active.source);

  function updateLaunchLinks() {
    const text = encodeURIComponent(currentText());
    act.chatgpt.href = `https://chatgpt.com/?q=${text}`;
    act.claude.href = `https://claude.ai/new?q=${text}`;
    act.gemini.href = `https://gemini.google.com/app?text=${text}`;
  }

  function fitEditor() {
    d.editor.style.height = 'auto';
    d.editor.style.height = `${Math.max(360, d.editor.scrollHeight + 4)}px`;
  }

  function setEditing(on) {
    act.edit.setAttribute('aria-pressed', String(on));
    d.editorWrap.hidden = !on;
    d.body.hidden = on;
    d.toc.classList.toggle('is-muted', on);
    if (on) { fitEditor(); d.editor.focus(); }
  }

  function showDetail(item, file) {
    if (!active) indexScroll = window.scrollY;
    active = item;
    const skill = item.kind === 'skill';

    d.kicker.textContent = skill ? `Skill · ${item.group}` : `Prompt #${item.number} · ${item.groupLabel}`;
    d.title.textContent = item.title;
    d.question.textContent = item.question;
    d.meta.textContent = skill
      ? `${item.filesLine} · ${fmt(item.words)} words`
      : [item.level, `${fmt(item.words)} words`, MODE_LABELS[item.mode] || item.mode].filter(Boolean).join(' · ');
    d.tags.replaceChildren(...(item.tags || []).map(tag => {
      const li = document.createElement('li');
      li.textContent = tag;
      return li;
    }));
    d.tags.hidden = !(item.tags || []).length;

    d.install.hidden = !skill;
    if (skill) {
      d.installZip.href = item.zip;
      d.installZip.setAttribute('download', `${item.slug}.zip`);
    }

    // A prompt opens in a chat and can be edited first. A skill is installed, so it downloads.
    setLabel(act.copy, skill ? 'Copy SKILL.md' : 'Copy');
    setLabel(act.link, 'Copy link');
    [act.edit, act.chatgpt, act.claude, act.gemini].forEach(el => { el.hidden = skill; });
    act.reset.hidden = true;
    act.download.hidden = !skill;
    if (skill) {
      act.download.href = item.zip;
      act.download.setAttribute('download', `${item.slug}.zip`);
    }
    act.source.href = item.link;
    act.source.querySelector('.btn-label').textContent = skill ? 'Source on GitHub' : 'Source';

    d.editor.value = item.source;
    setEditing(false);
    updateLaunchLinks();

    const used = new Set();
    d.body.innerHTML = renderMarkdown(withoutTitle(item.content));
    prepare(d.body, used);
    if (skill) renderFiles(item, used);
    else { d.files.replaceChildren(); d.files.hidden = true; }
    buildToc();

    const siblings = items.filter(other => other.kind === item.kind);
    const index = siblings.indexOf(item);
    setPager($('prev-link'), siblings[index - 1]);
    setPager($('next-link'), siblings[index + 1]);
    $('back-link').textContent = skill ? 'Back to all skills' : 'Back to all prompts';

    indexView.hidden = true;
    detailView.hidden = false;
    document.title = `${item.title} | ${pageTitle}`;
    d.title.focus({ preventScroll: true });
    markScrollingTables();

    // An old link to a skill that was folded into this one opens the file its text lives in now.
    const panel = file && filePanel(file);
    if (panel) {
      panel.open = true;
      jumpTo(panel);
      // Fonts and the page settle while loading; land again once they have.
      if (document.readyState !== 'complete') window.addEventListener('load', () => jumpTo(panel), { once: true });
    } else {
      jumpTo(0);
    }
  }

  function showIndex(scrollTo) {
    active = null;
    detailView.hidden = true;
    indexView.hidden = false;
    document.title = pageTitle;
    if (scrollTo !== undefined) jumpTo(scrollTo);
  }

  // Back to the list, at the place the reader left it. A new history entry, so the
  // browser's own Back still returns to the item.
  function leaveDetail(scrollTo = indexScroll) {
    history.pushState(null, '', location.pathname + location.search);
    showIndex(scrollTo);
  }

  d.editor.addEventListener('input', () => {
    act.reset.hidden = d.editor.value === active.source;
    updateLaunchLinks();
    fitEditor();
  });
  act.edit.addEventListener('click', () => setEditing(act.edit.getAttribute('aria-pressed') !== 'true'));
  act.reset.addEventListener('click', () => {
    d.editor.value = active.source;
    act.reset.hidden = true;
    updateLaunchLinks();
    fitEditor();
    d.editor.focus();
    announce('Back to the original text');
  });
  act.copy.addEventListener('click', () => copyFrom(act.copy, currentText(), active.kind === 'skill' ? 'SKILL.md' : 'Prompt'));
  act.link.addEventListener('click', () => copyFrom(act.link, `${location.origin}${location.pathname}#${active.id}`, 'Link'));
  $('back-link').addEventListener('click', e => { e.preventDefault(); leaveDetail(); });
  $('home-link').addEventListener('click', e => {
    e.preventDefault();
    if (active) leaveDetail(0);
    else jumpTo(0);
  });

  // ── Addresses ──

  function route(onLoad) {
    const hash = decodeURIComponent(location.hash.slice(1));
    let item = byId.get(hash);
    let file = null;
    const fold = !item && hash.startsWith('skill-') && data.aliases[hash.slice(6)];
    if (fold) {
      item = byId.get(fold.id);
      if (fold.file !== 'SKILL.md') file = fold.file;
      history.replaceState(null, '', `#${item.id}`);
    }
    if (item) { showDetail(item, file); return; }

    const fromDetail = Boolean(active);
    if (fromDetail) showIndex();
    if (SECTIONS.includes(hash)) {
      if ($(hash).hidden) clearFilters();
      // A click inside the list scrolls by itself. Coming from an item or a new page, land here.
      if (fromDetail || onLoad) jumpTo($(hash));
    } else if (fromDetail) {
      jumpTo(indexScroll);
    }
  }

  window.addEventListener('hashchange', () => route(false));

  // ── Keyboard ──

  document.addEventListener('keydown', e => {
    const typing = e.target.closest('input, textarea, select, [contenteditable="true"]');
    if ((e.key === 'k' && (e.metaKey || e.ctrlKey)) || (e.key === '/' && !typing)) {
      e.preventDefault();
      if (active) leaveDetail();
      search.focus();
      search.scrollIntoView({ block: 'center' });
    } else if (e.key === 'Escape') {
      if (e.target === search && search.value) { search.value = ''; applyFilters(); }
      else if (active && !typing) leaveDetail();
    }
  });

  // ── Start ──

  // The browser may restore the search box and the select after Back, so read them again.
  window.addEventListener('pageshow', applyFilters);
  applyFilters();
  route(true);
})();
