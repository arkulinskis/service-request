/* Something to show on every member page (ND check, screenshots). Two new people, a fresh address each run: Rosa (posts,
   has a snow season) and Hugo (helps). Ends signed in as Rosa. Resolves to window.SEED:
     season   #snow/<id> with a visit waiting for her yes, before and after photos     book     #book/<id>
     check    #bounty/<id> with proof to check     offers   #bounty/<id> with an offer
     block    #block/<code>     family   #family/join/<code>     people   the two accounts of this run */
(async function () {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 40000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what);
  }
  const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s));
  function type(input, value) {
    input.focus(); input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  const inputs = () => $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]').filter((x) => x.getClientRects().length);
  async function auth(which, values) {
    if (location.hash !== which) window.UI_READY = false;
    location.hash = which;
    await until(() => window.UI_READY && inputs().length === values.length, which);
    await sleep(300);
    inputs().forEach((x, i) => type(x, values[i]));
    const tick = $('.au-card input[type=checkbox]'); if (tick && !tick.checked) tick.click();
    $('.au-card .anvil-role-btn-block button').click();
    await until(() => location.hash.length > 1 && !/^#auth/.test(location.hash) && window.UI_READY, 'the first page after ' + which, 60000);
  }
  async function out() {
    $$('.ui-menu button').find((b) => /Sign out/.test(b.textContent)).click();
    await until(() => location.hash === '#landing' && window.UI_READY && $('.signed-out'), 'signed out');
  }
  async function call(name, ...args) {
    const r = JSON.parse(await window.srCall(name, JSON.stringify(args)));
    if (r && r.ok === false) throw new Error(name + ': ' + r.error);
    return r;
  }
  function picture(clear, size) {   // a drawn doorstep, with or without snow
    const c = document.createElement('canvas'); c.width = size; c.height = size * 0.75;
    const g = c.getContext('2d'), k = size / 400;
    g.scale(k, k); g.fillStyle = '#8fa9bd'; g.fillRect(0, 0, 400, 300); g.fillStyle = '#b98d62'; g.fillRect(60, 0, 280, 170); g.fillStyle = '#223a55'; g.fillRect(160, 30, 80, 140);
    g.fillStyle = clear ? '#7e7b74' : '#f4f8fb'; g.fillRect(130, 170, 140, 30); g.fillRect(115, 200, 170, 35); g.fillRect(100, 235, 200, 65);
    g.fillStyle = '#eef3f7'; g.beginPath(); g.ellipse(40, 270, 90, 70, 0, 0, 7); g.ellipse(360, 270, 90, 70, 0, 0, 7); g.fill();
    return c.toDataURL('image/jpeg', 0.85);
  }
  const place = { lat: 45.5405, lng: -73.6102, area: 'Villeray', address: '8123 rue Drolet' };
  const job = (title, task, base) => Object.assign({ task: task, title: title, details: 'The tools are on the front porch, please ring first.', size: 'small', when_date: '',
    when_note: 'This week', base: base, bonus: 0, bar: 80, checklist: ['Everything is done', 'The place is left tidy'], pay_method: 'either', photo_keys: [] }, place);
  try {
    const at = Date.now() + '-' + Math.random().toString(36).slice(2, 6), rosa = 'rosa' + at + '@example.com', hugo = 'hugo' + at + '@example.com', pw = 'Sr-' + at + '-Kq7x';
    const S = window.SEED = {}, id = encodeURIComponent;
    await auth('#auth/signup', ['Rosa Marin', rosa, pw]);
    const season = await call('season_start', Object.assign({ what: 'steps', depth: 5, price: 25, pay_method: 'either', note: 'The shovel is behind the door.' }, place));
    const j1 = await call('post_bounty', job('Clear the front steps', 'sidewalk', 25));
    const j2 = await call('post_bounty', job('Put the bins out on Sunday evening', 'curb', 20));
    const block = await call('save_block', { name: 'Our block of Drolet', headline: 'Need a hand on this block?', tasks: ['sidewalk', 'leaves', 'curb'], design: 'hazard', area: 'Villeray', lat: place.lat, lng: place.lng });
    S.block = '#block/' + id(block.block.code);
    const fam = await call('family_invite', 'parent', 'Daughter');
    S.family = '#family/join/' + id(fam.code);
    await out();
    await auth('#auth/signup', ['Hugo Petit', hugo, pw]);
    await call('season_join', season.code);
    await call('make_offer', j1.id, 'I live around the corner and have a good shovel.', 'Tonight', null);
    await call('make_offer', j2.id, 'I can do this on my way home, no problem.', 'Any evening', null);
    await out();
    await auth('#auth', [rosa, pw]);
    await call('season_answer', season.id, true);
    const b1 = await call('get_bounty', j1.id);
    await call('accept_offer', b1.bounty.offers_list[0].id);
    await call('visit_start', season.id, null);
    await out();
    await auth('#auth', [hugo, pw]);
    const s = await call('get_season', season.id), visit = s.season.live.id;
    for (const [kind, target] of [['visit', visit], ['bounty', j1.id]]) {
      for (const side of ['before', 'after']) await call('add_shot', kind, target, side, picture(side === 'after', 800), picture(side === 'after', 240));
    }
    await call('visit_step', visit, 'done', '');
    await call('submit_proof', j1.id, [true, true], 'All clear, salt is down.', [], 'cash', '', false);
    await out();
    await auth('#auth', [rosa, pw]);
    S.season = '#snow/' + id(season.id); S.check = '#bounty/' + id(j1.id); S.offers = '#bounty/' + id(j2.id); S.book = '#book/' + id(season.id);
    S.people = { rosa: rosa, hugo: hugo, pw: pw };
    return S;
  } catch (e) {
    return { error: String(e && e.message || e) };
  }
})();
