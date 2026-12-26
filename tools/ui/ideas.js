/* The ten ideas by real clicks, after tools/ui/seed.js in the same page (window.SEED). Payments off. Part of it is saves
   at the same moment on the real server: the same offer accepted twice, the same "It's clear" twice, two calls for one storm.
   Resolves to {ok, log}. */
(async function () {
  const log = [], bad = [], S = window.SEED, id = encodeURIComponent;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const $$ = (s) => Array.from(document.querySelectorAll(s)), $ = (s) => document.querySelector(s);
  const seen = (e) => !!e && e.getClientRects().length > 0;
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 20000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(120); }
    throw new Error('timed out waiting for: ' + what + ' on ' + location.hash + ' | ' + ($('.ui-main') || {}).innerText.slice(0, 200));
  }
  const text = () => $('.ui-main').innerText;
  const has = (re) => until(() => re.test(text()), String(re));
  async function open(hash) { if (location.hash !== hash) window.UI_READY = false; location.hash = hash; await until(() => window.UI_READY && location.hash === hash, hash); await sleep(300); }
  const press = async (re, root) => { const b = await until(() => $$((root || '') + ' button').find((x) => re.test(x.innerText.trim()) && seen(x)), 'button ' + re); b.click(); await sleep(500); };
  function type(i, v) { i.focus(); i.value = v; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); }
  const field = (label) => until(() => $$('.ui-main input, .ui-main textarea').find((x) => x.getAttribute('aria-label') === label && seen(x)), 'field ' + label);
  const raw = async (name, ...a) => JSON.parse(await window.srCall(name, JSON.stringify(a)));
  async function call(name, ...a) { const r = await raw(name, ...a); if (r && r.ok === false) throw new Error(name + ': ' + r.error); return r; }
  const eq = (what, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); log.push((ok ? 'ok   ' : 'BAD  ') + what); if (!ok) bad.push(what + ': ' + JSON.stringify(got) + ' not ' + JSON.stringify(want)); };
  async function out() { $$('.ui-menu button').find((b) => /Sign out/.test(b.textContent)).click(); await until(() => location.hash === '#landing' && window.UI_READY && $('.signed-out'), 'signed out'); }
  async function sign(email) {
    await open('#auth'); const i = await until(() => { const x = $$('.au-card input[type=email], .au-card input[type=password]').filter(seen); return x.length === 2 && x; }, 'sign in');
    type(i[0], email); type(i[1], S.people.pw); $('.au-card .anvil-role-btn-block button').click(); await until(() => !/^#auth/.test(location.hash) && window.UI_READY, 'signed in', 40000);
  }
  try {
    // 1. snow season: the yes, twice at the same moment, then the money
    await open(S.season); await has(/says it's clear/);
    const sid = decodeURIComponent(S.season.split('/')[1]), v = (await call('get_season', sid)).season.live.id;
    const two = await Promise.all([raw('visit_step', v, 'ok', ''), raw('visit_step', v, 'ok', '')]);
    eq('one yes per storm', two.map((x) => x.ok).sort(), [false, true]);
    await open('#snow'); await open(S.season); await has(/Pay Hugo \$25/);
    await press(/^I've paid/); await press(/^Send$/, '.modal, .anvil-modal'); await has(/Paid\b/);
    const calls = await Promise.all([raw('visit_start', sid, null), raw('visit_start', sid, null)]);
    eq('one visit per storm', calls.filter((x) => x.ok !== false).length >= 1 && (await call('get_season', sid)).season.visits.length, 1);

    // 2. photos: a proof is only an after photo, checked by the poster; then book again and the circle
    await open(S.check); await has(/Before and after/);
    eq('before and after pair', $$('.srn-pair').length, 1);
    const img = $('.srn-pair img'); await until(() => img.complete && img.naturalWidth > 100, 'the photo itself');
    await press(/^Validate the work/); await has(/Time to pay Hugo/); await press(/^I've paid/); await has(/Marked as paid/);

    // 3. the stop list in the full form
    await open('#post/leaves'); const t = $$('.ps-page textarea').find(seen); type(t, 'Rake the leaves and also clean the gutters on the roof of the house please');
    await press(/^Next/); await has(/not for the board/); eq('stop list before the third step', $$('.srn-stop a[href^="https://www.rbq"]').length > 0, true);
    type(t, 'Rake the leaves. Also wipe the roof of my car.'); await press(/^Next/); await has(/Where is the job/);

    // 4. the simple way: every question by clicks (the address comes from the poster on the street)
    await open('#simple/curb/' + S.block.split('/')[1]); await has(/How big/); await press(/^Small/); await press(/^Any day/); await has(/From the poster/);
    type(await field('Your street address'), '8125 rue Drolet'); await press(/^Next/); await has(/own suggestion/); await press(/^More/); await press(/^Next/); await has(/\$25 after the work/);
    log.push('ok   simple way read back');

    // 5. family: Rosa asks for help, Hugo opens the link
    await out(); await open(S.family); await has(/asks for your help/); await sign(S.people.hugo);
    await open(S.family); $$('.srn-page input[type=checkbox]')[0].click(); await sleep(200); await press(/^I agree/); await has(/Waiting for Rosa/);
    // Hugo: money received on both, then the job is done
    await open(S.season); await press(/^I got it/); await has(/Paid and received/);
    await open(S.check); await press(/^Yes, I got it/); await press(/^Yes, I got it/, '.modal, .anvil-modal'); await has(/Job done/);
    // trips: two offers at once from the page
    await open('#trips'); await has(/Plan this trip/); await press(/^Plan this trip/);
    type(await field('One message for all of them'), 'Hello! I am in your street that day and can do yours too.'); type(await field('When?'), 'Saturday'); await press(/^Send the offers/); await has(/Your trip/);
    await out(); await sign(S.people.rosa);
    await open(S.check); await has(/Book Hugo again/); await press(/^Add Hugo to my trusted/); await press(/^Book Hugo again/); await press(/^Ask Hugo first/, '.modal, .anvil-modal');
    await until(() => location.hash !== S.check, 'the new job'); await has(/Your circle is asked first/); log.push('ok   booked again, circle first');
    await open('#circle'); await has(/Take Hugo out/);
    await open('#family'); await has(/would like to help you/); $$('.srn-page input[type=checkbox]')[0].click(); await sleep(200); await press(/^I agree/); await has(/helps you/); await has(/Limit: \$80/);

    // 6. the call desk
    await open('#desk'); await has(/Say this first/); await press(/^Read it back/); await until(() => seen($('.srn-page .anvil-role-msg-error')), 'the desk asks for the yes first'); log.push('ok   desk needs a yes to the script');
    // 7. the same offer accepted twice at the same moment
    const oid = (await call('get_bounty', decodeURIComponent(S.offers.split('/')[1]))).bounty.offers_list[0].id;
    eq('one booking', (await Promise.all([raw('accept_offer', oid), raw('accept_offer', oid)])).map((x) => x.ok).sort(), [false, true]); await open(S.offers); await has(/is booked/);
    await open('#prices'); await has(/suggest/i); await open('#checks'); type(await field('Their first name'), 'Luc'); await press(/^Make the link/); await has(/Waiting for Luc/);
    log.push(bad.length ? 'PROBLEMS: ' + bad.join(' | ') : 'PASSED');
    return { ok: !bad.length, log: log };
  } catch (e) {
    log.push(String(e && e.message || e)); return { ok: false, log: log.concat(bad) };
  }
})();
