/* Service Request, New Dawn pieces that need JavaScript (plain functions on window.SRN, called from Python):
     SRN.yard(el, {cm, clear, landing})  the small front yard in 3D: drag the shovel and the snow really moves.
     SRN.job(name) / SRN.go()            the landing's buttons: which job, and do it.
     SRN.qr(url, scope)                  draws QR codes into .srn-qr (qrcode.js loads the first time)
     SRN.pair(data)                      HTML of a before/after pair with a slider
     SRN.speak(text), SRN.toView(sel), SRN.focusHead()
   The yard is a height map: each grid point has its own snow height, the shovel takes it from where it passes and
   piles it at the side. The camera never moves, nothing follows the scroll. */
(function () {
  var S = window.SRN = {}, esc = function (s) { return window.UI.esc(s); };

  // ---------------------------------------------------------------- small helpers
  S.qr = function (url, scope) {
    function draw() {
      document.querySelectorAll((scope || '') + ' .srn-qr').forEach(function (el) {
        if (el.dataset.done) return;
        var q = window.qrcode(0, 'M'); q.addData(url); q.make();
        el.innerHTML = q.createSvgTag({ cellSize: 4, margin: 0, scalable: true }); el.dataset.done = 1;
      });
    }
    setTimeout(function () {
      if (window.qrcode) return draw();
      var s = document.createElement('script'); s.src = '_/theme/qrcode.js'; s.onload = draw; document.head.appendChild(s);
    }, 60);
  };
  S.speak = function (text) {
    var sy = window.speechSynthesis;
    if (!sy) return;
    sy.cancel();
    var u = new SpeechSynthesisUtterance(text); u.lang = 'en-CA'; u.rate = 0.92; sy.speak(u);
  };
  S.toView = function (sel) { setTimeout(function () { var e = document.querySelector(sel); if (e) e.scrollIntoView({ behavior: calm() ? 'auto' : 'smooth', block: 'center' }); }, 80); };
  S.focusHead = function () { var h = document.querySelector('.srn-head h1'); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } };
  function calm() { return matchMedia('(prefers-reduced-motion: reduce)').matches; }

  S.pair = function (d) {
    var b = d.shots.before || [], a = d.shots.after || [], n = Math.max(b.length, a.length), out = '';
    for (var i = 0; i < n; i++) {
      if (b[i] && a[i]) {
        out += '<figure class="srn-pair" style="--cut:50%"><img src="' + esc(d.api + a[i].full) + '" alt="After"><img class="srn-pair-b" src="' + esc(d.api + b[i].full) + '" alt="Before">' +
          '<span class="srn-pair-l">Before</span><span class="srn-pair-r">After</span><i aria-hidden="true"></i>' +
          '<input type="range" min="0" max="100" value="50" aria-label="Slide between before and after" oninput="this.parentNode.style.setProperty(\'--cut\', this.value + \'%\')"></figure>';
      } else {
        var one = b[i] || a[i];
        out += '<figure class="srn-pair srn-one"><img src="' + esc(d.api + one.full) + '" alt="' + (b[i] ? 'Before' : 'After') + '"><span class="srn-pair-l">' + (b[i] ? 'Before' : 'After') + '</span></figure>';
      }
    }
    var ends = d.shots.ends ? new Date(d.shots.ends).toLocaleDateString([], { day: 'numeric', month: 'long', year: 'numeric' }) : '';
    return '<div class="srn-pairs">' + out + '</div>' + (ends ? '<p class="srn-small">Only the two of you see these, and a moderator if one is asked. They end on ' + esc(ends) + '.</p>' : '');
  };

  // ---------------------------------------------------------------- the yard
  var JOBS = {
    snow: { task: 'sidewalk', say: 'Clear the steps', open: 'OPEN', price: '$20', done: 'The steps are clear. That was a $20 job.' },
    leaves: { task: 'leaves', say: 'Rake the leaves', open: 'OPEN', price: '$25', done: 'Raked and bagged. That was a $25 job.' },
    dog: { task: 'dogwalk', say: 'Walk the dog', open: 'OPEN', price: '$20', done: 'Back home, happy dog. That was a $20 job.' }
  };
  var cur = null;
  S.job = function (name) { if (cur) cur.setJob(name); else say(name, false); };
  S.go = function () { if (cur) cur.go(); };
  function say(job, done) {
    var b = document.querySelector('[data-srn-go]'), l = document.querySelector('[data-srn-say]');
    if (b) b.querySelector('span').textContent = done ? 'Again' : JOBS[job].say;
    if (l) l.textContent = done ? JOBS[job].done : '';
    document.querySelectorAll('[data-srn-job]').forEach(function (x) { x.setAttribute('aria-pressed', x.getAttribute('data-srn-job') === job ? 'true' : 'false'); });
    document.querySelectorAll('[data-srn-post]').forEach(function (x) { x.setAttribute('href', '#simple/' + JOBS[job].task); });
  }

  function still(cm, clear) {
    return '<svg class="nd-still" viewBox="0 0 640 420" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><path d="M0 250h640v170H0z" fill="var(--srn-snow)"/>' +
      '<path d="M200 70h240v190H200z" fill="var(--srn-wall)" stroke="var(--srn-line)" stroke-width="4"/><path d="M180 76 320 14l140 62z" fill="var(--srn-snow)" stroke="var(--srn-line)" stroke-width="4"/>' +
      '<path d="M290 130h60v106h-60z" fill="#ffd400" stroke="var(--srn-line)" stroke-width="4"/><path d="M222 120h44v50h-44zM374 120h44v50h-44z" fill="var(--srn-glass)" stroke="var(--srn-line)" stroke-width="4"/>' +
      '<path d="M270 236h100v14H270zM260 250h120v16H260zM250 266h140v18H250z" fill="#8d897e" stroke="var(--srn-line)" stroke-width="3"/>' + (clear ? '<path d="M262 284h116l60 136H202z" fill="#8d897e"/>' : '<path d="M244 290q76-34 152 0l56 130H188z" fill="var(--srn-snow)" stroke="var(--srn-shade)" stroke-width="3"/>') +
      '<path d="M96 60v200" stroke="#5a4636" stroke-width="16"/><path d="m96 130-44-50m44 20 40-52" stroke="#5a4636" stroke-width="8"/><g transform="translate(150 292)"><path d="M0 0v66" stroke="var(--srn-line)" stroke-width="6"/><path d="M-26-34h64v36h-64z" fill="#ffd400" stroke="#111" stroke-width="4"/></g></svg>';
  }

  S.yard = function (el, opt) {
    if (!el) return;
    opt = opt || {};
    if (cur && cur.el !== el && cur.h) { cur.h.dispose(); cur = null; }
    var cm = opt.cm == null || opt.landing ? 14 : Math.min(40, opt.cm);
    if (cur && cur.el === el) cur.label = opt.label;
    if (cur && cur.el === el && cur.set) { cur.set(cm, !!opt.clear); return; }
    el.classList.add('nd-stage', 'srn-yard');
    el.innerHTML = still(cm, opt.clear);
    var me = cur = { el: el, job: 'snow', label: opt.label, setJob: function (j) { me.job = j; say(j, false); }, go: function () { say(me.job, true); }, set: null };
    if (opt.landing) say('snow', false);
    if (!window.ND) return;
    me.h = window.ND.stage(el, { fov: 34, camera: [1.6, 6.3, 12.4], look: [0.1, 0.15, 0.5], build: function (c) { return yard(c, me, cm, !!opt.clear, !!opt.landing); } });
  };

  function yard(c, me, cm, clear, landing) {
    var T = c.THREE, small = c.small, g = new T.Group(); c.scene.add(g);
    var NX = small ? 60 : 84, NZ = small ? 40 : 56, X0 = -6.4, X1 = 6.4, Z0 = -2.6, Z1 = 5.2, dx = (X1 - X0) / NX, dz = (Z1 - Z0) / NZ;
    var mats = [], geos = [], texs = [];
    function mat(col, o) { var m = new T.MeshLambertMaterial(Object.assign({ color: col }, o || {})); mats.push(m); return m; }
    var M = { wall: mat('#e8d9b8'), dark: mat('#151515'), door: mat('#ffd400'), stone: mat('#8d897e'), path: mat('#a7a295'), lawn: mat('#7d9a55'), wood: mat('#6a4e39'), car: mat('#c42b1c'),
      glass: mat('#bcd7e8'), snow: mat('#ffffff'), leaf: mat('#d9772b'), dog: mat('#b98148'), white: mat('#f4f2ec'), blue: mat('#2f6fed') };
    var far = mat('#7d9a55'), road = mat('#4b4a48');
    var line = new T.LineBasicMaterial({ color: '#111' }); mats.push(line);
    function box(w, h, d, m, x, y, z, parent, edge) {
      var ge = new T.BoxGeometry(w, h, d); geos.push(ge);
      var o = new T.Mesh(ge, m); o.position.set(x, y, z); (parent || g).add(o);
      if (edge !== false) { var eg = new T.EdgesGeometry(ge); geos.push(eg); o.add(new T.LineSegments(eg, line)); }
      return o;
    }
    // ground
    box(12.8, .1, 7.8, M.lawn, 0, -.07, 1.3, null, false);
    box(46, .1, 14, far, 0, -.1, -1.9, null, false); box(46, .1, 6, road, 0, -.12, 8.1, null, false); box(46, .16, .2, M.stone, 0, -.06, 5.16, null, false); box(46, .05, 1.2, M.stone, 0, -.005, 4.5, null, false);
    box(1.5, .04, 4.2, M.path, 0, 0, 1.4, null, false); box(12.8, .05, 1.2, M.stone, 0, 0, 4.5, null, false); box(2.6, .04, 6.2, M.path, 3.9, 0, .5, null, false);
    // the house front
    box(6.4, 3.3, .5, M.wall, -.2, 1.65, -2.75);
    box(1.1, 1.9, .1, M.door, 0, 1.7, -2.46); box(.09, .09, .1, M.dark, .36, 1.65, -2.38, null, false);
    box(1.2, 1.1, .08, M.glass, -1.9, 1.95, -2.47); box(1.2, 1.1, .08, M.glass, 1.75, 1.95, -2.47);
    box(7, .34, 1.3, M.dark, -.2, 3.42, -2.5); box(6.9, .3, 1.24, M.snow, -.2, 3.72, -2.48, null, false);
    for (var i = 0; i < 3; i++) box(2.1, .25 * (3 - i), .5, M.stone, 0, .125 * (3 - i), -2.15 + i * .5);
    // car
    var car = new T.Group(); car.position.set(3.9, 0, .5); g.add(car);
    box(1.7, .55, 3.2, M.car, 0, .55, 0, car); box(1.45, .5, 1.6, M.glass, 0, 1.05, -.15, car); box(1.5, .06, 1.62, M.car, 0, 1.32, -.15, car);
    [[-.8, 1], [.8, 1], [-.8, -1], [.8, -1]].forEach(function (p) { box(.22, .5, .5, M.dark, p[0], .28, p[1], car, false); });
    var cap = box(1.46, .3, 1.6, M.snow, 0, 1.48, -.15, car, false), hood = box(1.6, .2, .75, M.snow, 0, .92, 1.15, car, false);
    // tree (tap it for leaves)
    var tree = new T.Group(); tree.position.set(-4.1, 0, .4); g.add(tree); tree.userData.job = 'leaves';
    var tg = new T.CylinderGeometry(.13, .22, 2.6, 7); geos.push(tg); var trunk = new T.Mesh(tg, M.wood); trunk.position.y = 1.3; tree.add(trunk);
    var cg = new T.IcosahedronGeometry(1, 0); geos.push(cg); var crownMat = mat('#e9eef2'), crown = [];
    [[0, 3, 0, 1.05], [.75, 2.55, .2, .72], [-.75, 2.5, -.1, .76]].forEach(function (p) { var m = new T.Mesh(cg, crownMat); m.position.set(p[0], p[1], p[2]); m.scale.setScalar(p[3]); tree.add(m); crown.push(m); });
    // letterbox
    box(.12, .9, .12, M.wood, 1.7, .45, 3.2); box(.42, .34, .6, M.blue, 1.7, 1.02, 3.2);
    // dog (tap it for a walk)
    var dog = new T.Group(); dog.position.set(2.85, .1, 3.15); dog.userData.job = 'dog'; g.add(dog);
    box(.36, .34, .78, M.dog, 0, .42, 0, dog); var head = box(.34, .34, .36, M.dog, 0, .72, .46, dog); box(.16, .13, .18, M.dark, 0, -.05, .24, head, false);
    box(.09, .2, .07, M.wood, -.15, .2, -.05, head, false); box(.09, .2, .07, M.wood, .15, .2, -.05, head, false);
    var tail = box(.08, .34, .08, M.dog, 0, .66, -.42, dog, false); tail.rotation.x = -.5;
    var legs = [[-.12, .28], [.12, .28], [-.12, -.28], [.12, -.28]].map(function (p) { return box(.1, .28, .1, M.dog, p[0], .14, p[1], dog, false); });
    box(.4, .08, .1, M.door, 0, .6, .3, dog, false);
    // the price sign: front "OPEN", back "DONE"
    var sign = new T.Group(); sign.position.set(-2.35, 0, 3.4); g.add(sign);
    box(.1, 1.3, .1, M.dark, 0, .65, 0, sign, false); var plate = new T.Group(); plate.position.y = 1.65; sign.add(plate);
    box(1.5, .95, .06, M.dark, 0, 0, 0, plate, false);
    function face(top, big, bg, fg, back) {
      var k = document.createElement('canvas'); k.width = 300; k.height = 190; var q = k.getContext('2d');
      q.fillStyle = bg; q.fillRect(0, 0, 300, 190); q.fillStyle = fg; q.textAlign = 'center'; q.font = '46px "Archivo Black", Arial Black, sans-serif'; q.fillText(top, 150, 60);
      q.font = (big.length > 5 ? 56 : 88) + 'px "Archivo Black", Arial Black, sans-serif'; q.fillText(big, 150, 152);
      var t = new T.CanvasTexture(k); t.colorSpace = T.SRGBColorSpace; texs.push(t);
      var m = new T.MeshBasicMaterial({ map: t }); mats.push(m); var ge = new T.PlaneGeometry(1.4, .86); geos.push(ge);
      var p = new T.Mesh(ge, m); p.position.z = back ? -.04 : .04; if (back) p.rotation.y = Math.PI; plate.add(p); return p;
    }
    var faces = [];
    function setSign() {
      faces.forEach(function (f) { plate.remove(f); });
      if (landing) { var j = JOBS[me.job]; faces = [face(j.open, j.price, '#ffd400', '#111'), face('DONE', j.price, '#12704f', '#fff', true)]; }
      else faces = [face('SNOW', me.label || Math.round(cm) + ' cm', '#ffd400', '#111'), face('CLEAR', '✓', '#12704f', '#fff', true)];
    }
    // shovel (rake for leaves)
    var tool = new T.Group(); g.add(tool); box(.07, 1.7, .07, M.wood, 0, 1.05, -.34, tool, false).rotation.x = -.42; box(.34, .07, .07, M.dark, 0, 1.84, -.68, tool, false);
    var blade = box(.74, .1, .5, M.door, 0, .1, .1, tool); blade.rotation.x = .16; tool.position.set(1.2, 0, 2.4);
    // the snow: a height map
    var H = new Float32Array((NX + 1) * (NZ + 1)), B = new Float32Array(H.length), goal = [], base0 = 0, full = 0;
    var ge = new T.PlaneGeometry(X1 - X0, Z1 - Z0, NX, NZ); ge.rotateX(-Math.PI / 2); ge.translate((X0 + X1) / 2, 0, (Z0 + Z1) / 2); geos.push(ge);
    var P = ge.attributes.position, sheet = new T.Mesh(ge, M.snow); g.add(sheet);
    function stepH(x, z) { if (Math.abs(x) > 1.05 || z > -.9) return 0; return z < -1.9 ? .75 : z < -1.4 ? .5 : .25; }
    function noise(x, z) { return .5 + .25 * Math.sin(x * 1.9 + z * .7) + .25 * Math.sin(z * 2.3 - x * 1.1); }
    function fill() {
      full = cm <= 0 ? 0 : .07 + cm * .022; goal = [];
      for (var i = 0; i < H.length; i++) {
        var x = P.getX(i), z = P.getZ(i); B[i] = stepH(x, z);
        var on = Math.abs(x) < (z < -.8 ? 1.12 : .78) && z < 3.75;
        var h = full * (.75 + .5 * noise(x, z)); if (z > 3.8) h *= .55;
        if (me.job === 'leaves') h = 0;
        if (clear && on && z > -2.45) h = 0; else if (clear && Math.abs(x) < 1.5 && z < 3.7) h *= 1.35;
        H[i] = h; if (on && z > -2.35) goal.push(i);
      }
      base0 = goal.reduce(function (s, i) { return s + H[i]; }, 0); lift();
    }
    function lift() { for (var i = 0; i < H.length; i++) P.setY(i, H[i] > .015 ? B[i] + H[i] : -.2); P.needsUpdate = true; ge.computeVertexNormals(); }
    function snowAt(x, z) { var i = Math.round((x - X0) / dx), k = Math.round((z - Z0) / dz); if (i < 0 || k < 0 || i > NX || k > NZ) return 0; return H[k * (NX + 1) + i]; }
    // flying bits
    var BN = small ? 40 : 80, bg = new T.BoxGeometry(.09, .09, .09); geos.push(bg); var bits = new T.InstancedMesh(bg, M.snow, BN), bp = [], mx = new T.Matrix4(), qt = new T.Quaternion(), sc = new T.Vector3(), v3 = new T.Vector3();
    bits.frustumCulled = false; for (i = 0; i < BN; i++) bp.push({ l: 0 }); g.add(bits); var bi = 0;
    function burst(x, y, z, side) { for (var k = 0; k < 2; k++) { var b = bp[bi = (bi + 1) % BN]; b.l = 1; b.x = x; b.y = y + .1; b.z = z; b.vx = side * (1 + Math.random() * 1.6); b.vy = 1.4 + Math.random() * 1.5; b.vz = (Math.random() - .5); } }
    function scoop(x, z, r) {
      var moved = 0;
      for (var i = 0; i < H.length; i++) {
        var a = P.getX(i) - x, b = P.getZ(i) - z, d = Math.sqrt(a * a + b * b);
        if (d < r && H[i] > 0) { var t = d < r * .72 ? H[i] : H[i] * .55 * (1 - (d - r * .72) / (r * .28)); H[i] -= t; if (H[i] < .03) H[i] = 0; moved += t; }
      }
      if (moved > .02) {
        var side = x >= 0 ? 1 : -1, px = Math.abs(x) < 1.1 ? side * 1.45 : x + side * .8;
        for (i = 0; i < H.length; i++) { a = P.getX(i) - px; b = P.getZ(i) - z; d = a * a + b * b; if (d < .34 && Math.abs(P.getX(i)) > (P.getZ(i) < -.8 ? 1.16 : 1.02)) H[i] = Math.min(1.05, H[i] + moved * .035 * (1 - d / .34)); }
        lift(); if (!c.still) burst(x, stepH(x, z) + .2, z, side);
      }
      return moved;
    }
    // leaves
    var LN = small ? 90 : 170, lg = new T.PlaneGeometry(.2, .15); lg.rotateX(-Math.PI / 2); geos.push(lg);
    var lm = [mat('#d9772b', { side: T.DoubleSide }), mat('#e8b021', { side: T.DoubleSide })], L = [], li = lm.map(function (m) { var im = new T.InstancedMesh(lg, m, LN / 2 | 0); im.frustumCulled = false; g.add(im); return im; });
    for (i = 0; i < (LN / 2 | 0) * 2; i++) L.push({ x: 0, y: -9, z: 0, a: i, fall: 0, m: i % 2, k: i >> 1 });
    var sack = new T.Group(); sack.position.set(-1.4, 0, 1.2); g.add(sack); box(.8, 1.05, .6, mat('#c9a26b'), 0, .52, 0, sack); sack.visible = false;
    function drop() { L.forEach(function (l) { var a = Math.random() * 6.3, r = Math.sqrt(Math.random()) * 2.5; l.x = Math.max(-6, -3.7 + Math.cos(a) * r); l.z = Math.max(-1.9, Math.min(3.4, .8 + Math.sin(a) * r * .95)); l.fall = c.still ? 0 : 2 + Math.random() * 2; l.in = false; }); sack.visible = false; leaves(0); }
    function leaves(dt) {
      L.forEach(function (l) {
        if (l.fall > 0) l.fall = Math.max(0, l.fall - dt * 1.7);
        qt.setFromAxisAngle(v3.set(.2, 1, .1).normalize(), l.a + l.fall * 2); sc.setScalar(l.in ? 0.001 : 1);
        mx.compose(v3.set(l.x + Math.sin(l.a + l.fall * 3) * .18 * l.fall, .06 + (l.a % 5) * .012 + l.fall, l.z), qt, sc); li[l.m].setMatrixAt(l.k, mx);
      });
      li.forEach(function (x) { x.instanceMatrix.needsUpdate = true; });
    }
    function rake(x, z) {
      L.forEach(function (l) {
        if (l.in || l.fall > .3) return; var a = l.x - x, b = l.z - z, d = Math.sqrt(a * a + b * b);
        if (d < .85) { l.x += (sack.position.x - l.x) * .3; l.z += (sack.position.z - l.z) * .3; }
        a = l.x - sack.position.x; b = l.z - sack.position.z; if (a * a + b * b < .4) { l.in = true; sack.visible = true; }
      });
    }
    // state
    var plan = null, spun = 0, want = 0, done = false, walk = null, drag = false, dirty = 0;
    function finish() { if (done) return; done = true; want = Math.PI; if (c.still) { spun = want; plate.rotation.y = want; } if (landing) say(me.job, true); }
    function check() {
      if (done) return;
      if (me.job === 'snow' && base0 > 0) { var left = goal.reduce(function (s, i) { return s + H[i]; }, 0); if (left < base0 * .14) { goal.forEach(function (i) { H[i] = 0; }); lift(); finish(); } }
      if (me.job === 'leaves' && L.filter(function (l) { return !l.in; }).length < L.length * .1) { L.forEach(function (l) { l.in = true; }); finish(); }
    }
    function look() {
      var dark = document.documentElement.classList.contains('ui-dark'), snowy = me.job !== 'leaves';
      M.snow.color.set(dark ? '#c9d4e6' : '#f8fbff'); M.snow.emissive.set(dark ? '#000' : '#2c3036'); far.emissive.copy(snowy && cm > 1 ? M.snow.emissive : new T.Color('#000')); far.color.copy(snowy && cm > 1 ? M.snow.color : M.lawn.color); road.color.set(dark ? '#24262b' : '#5c5b58'); M.wall.color.set(dark ? '#4d4637' : '#e8d9b8'); line.color.set(dark ? '#000' : '#111');
      M.glass.color.set(dark ? '#ffd76a' : '#bcd7e8'); M.glass.emissive.set(dark ? '#c98a10' : '#000'); sun.intensity = dark ? 1.5 : 2.3; sky.intensity = dark ? .95 : 1.15;
      crownMat.color.set(snowy ? (dark ? '#aab6c8' : '#e9eef2') : '#d9772b'); cap.visible = hood.visible = snowy && cm > 1;
    }
    function reset(j) {
      me.job = j; done = false; want = 0; spun = 0; plate.rotation.y = 0; plan = null; walk = null; dog.position.set(2.85, .1, 3.15); dog.rotation.y = 0; tool.visible = j !== 'dog';
      blade.scale.set(1, 1, 1); fill(); if (clear && !landing) { done = true; want = spun = Math.PI; plate.rotation.y = Math.PI; }
      L.forEach(function (l) { l.in = true; }); sack.visible = false; if (j === 'leaves') drop(); else leaves(0);
      setSign(); look(); dirty = 1; put(.2, 3.1);
    }
    function route() {
      var r = [], k;
      if (me.job === 'snow') { for (k = 0; k <= 13; k++) { var z = -2.2 + k * .455; r.push([k % 2 ? .45 : -.45, z], [k % 2 ? -.45 : .45, z]); } }
      else for (k = 0; k < 9; k++) { r.push([-5.8 + (k % 2) * 4.6, -1.7 + k * .62], [-1.4, 1.2]); }
      return r;
    }
    function go() {
      if (done) reset(me.job);
      if (c.still || calm()) {
        if (me.job === 'snow') route().forEach(function (p) { scoop(p[0], p[1], .62); });
        if (me.job === 'leaves') { L.forEach(function (l) { l.in = true; }); sack.visible = true; leaves(0); }
        finish(); spun = want; plate.rotation.y = spun; check(); if (me.h) me.h.redraw(); return;
      }
      if (me.job === 'dog') { walk = 0; return; }
      if (landing) say(me.job, false);
      plan = route();
    }
    me.setJob = function (j) { if (!JOBS[j]) return; reset(j); say(j, false); if (me.h) me.h.redraw(); };
    me.go = go;
    me.set = function (n, cl) { cm = n; clear = cl; reset('snow'); if (me.h) me.h.redraw(); };
    // light
    var sky = new T.HemisphereLight('#ffffff', '#b9b2a0', 1.75), sun = new T.DirectionalLight('#fff4dc', 2.1); sun.position.set(-8, 6, 5); c.scene.add(sky, sun);
    // hand
    var ray = new T.Raycaster(), pt = new T.Vector2(), flat = new T.Plane(new T.Vector3(0, 1, 0), -.15), hit = new T.Vector3();
    function at(e) { var r = c.el.getBoundingClientRect(); pt.set((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2); ray.setFromCamera(pt, c.camera); return ray.ray.intersectPlane(flat, hit); }
    function put(x, z) { x = Math.max(-6, Math.min(6, x)); z = Math.max(-2.3, Math.min(4.9, z)); tool.position.set(x, stepH(x, z) + Math.min(.3, snowAt(x, z) * .8), z); }
    function work(x, z) { if (me.job === 'snow') scoop(x, z, .6); else if (me.job === 'leaves') rake(x, z); check(); }
    var lastX = 0, lastZ = 0;
    function down(e) {
      if (e.target.closest && e.target.closest('a,button,input')) return;
      at(e); if (landing) { var h = ray.intersectObjects([tree, dog], true)[0]; if (h) { var o = h.object; while (o && !o.userData.job) o = o.parent; if (o) { me.setJob(o.userData.job); if (o.userData.job === 'dog') go(); return; } } }
      if (me.job === 'dog') return; drag = true; plan = null; put(hit.x, hit.z); lastX = hit.x; lastZ = hit.z; work(tool.position.x, tool.position.z); if (c.still && me.h) me.h.redraw();
    }
    function move(e) {
      if (me.job === 'dog' || plan || !at(e)) return;
      if (drag) { var n = Math.min(12, Math.ceil(Math.hypot(hit.x - lastX, hit.z - lastZ) / .3)); for (var k = 1; k <= n; k++) { put(lastX + (hit.x - lastX) * k / n, lastZ + (hit.z - lastZ) * k / n); work(tool.position.x, tool.position.z); } lastX = hit.x; lastZ = hit.z; if (c.still && me.h) me.h.redraw(); }
      else if (e.pointerType === 'mouse') put(hit.x, hit.z);
    }
    function up() { drag = false; }
    c.el.addEventListener('pointerdown', down); c.el.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
    var mo = new MutationObserver(function () { look(); if (me.h) me.h.redraw(); }); mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });
    reset('snow');
    if (document.fonts && document.fonts.load) document.fonts.load('40px "Archivo Black"').then(function () { setSign(); if (me.h) me.h.redraw(); });
    return {
      resize: function (w, h) { var a = w / h; c.camera.position.set(1.6, a < 1.1 ? 7.6 : 6.3, a < 1.1 ? 15.2 : a > 1.9 ? 13.6 : 12.6); c.camera.lookAt(a < 1.1 ? -.2 : .1, a > 1.9 ? 1 : .5, .5); },
      frame: function (t, dt) {
        if (plan) {
          var go2 = plan[0], ax = go2[0] - tool.position.x, az = go2[1] - tool.position.z, d = Math.hypot(ax, az), sp = (me.job === 'snow' ? 7 : 9) * dt;
          if (d <= sp) { put(go2[0], go2[1]); plan.shift(); } else put(tool.position.x + ax / d * sp, tool.position.z + az / d * sp);
          work(tool.position.x, tool.position.z);
          if (!plan.length) { plan = null; if (!done) { (me.job === 'snow' ? goal.forEach(function (i) { H[i] = 0; }) : L.forEach(function (l) { l.in = true; })); lift(); finish(); } }
        }
        if (walk != null) {
          walk += dt / 4.2; var w = Math.min(1, walk), out = w < .5 ? w * 2 : 2 - w * 2; dog.position.set(2.85 - out * 7, .12, 3.15 + Math.min(1, out * 4) * 1.35); dog.rotation.y = w < .5 ? -Math.PI / 2 : Math.PI / 2;
          legs.forEach(function (l, i) { l.rotation.x = Math.sin(t * 16 + (i % 3 ? Math.PI : 0)) * .7; });
          if (walk >= 1) { walk = null; dog.position.set(2.85, .1, 3.15); dog.rotation.y = 0; legs.forEach(function (l) { l.rotation.x = 0; }); finish(); }
        }
        tail.rotation.z = Math.sin(t * (walk != null ? 14 : 5)) * .5;
        dog.position.y = .02 + (me.job === 'leaves' ? 0 : snowAt(dog.position.x, dog.position.z) * .75);
        if (spun !== want) { spun += (want - spun) * Math.min(1, dt * 7); if (Math.abs(want - spun) < .01) spun = want; plate.rotation.y = spun; }
        if (me.job === 'leaves') leaves(dt);
        var any = false;
        for (var i = 0; i < BN; i++) { var b = bp[i]; if (b.l > 0) { any = true; b.l -= dt * 1.3; b.x += b.vx * dt; b.y += b.vy * dt; b.z += b.vz * dt; b.vy -= 7 * dt; if (b.y < .05) b.l = 0; } sc.setScalar(b.l > 0 ? 1 : .0001); mx.compose(v3.set(b.x || 0, b.l > 0 ? b.y : -5, b.z || 0), qt.identity(), sc); if (any || dirty) bits.setMatrixAt(i, mx); }
        bits.instanceMatrix.needsUpdate = true; dirty = 0;
      },
      dispose: function () {
        mo.disconnect(); c.el.removeEventListener('pointerdown', down); c.el.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up);
        geos.concat(mats, texs).forEach(function (x) { x.dispose(); }); if (cur === me) cur = null;
      }
    };
  }
})();
