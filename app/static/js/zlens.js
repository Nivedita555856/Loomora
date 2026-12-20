(function () {
  var configEl = document.getElementById("zlens-config");
  var cfg = configEl ? configEl.dataset : {};
  var CONSENT_KEY = "loomora_analytics_consent";
  var SESSION_TIMEOUT = 30 * 60 * 1000;
  var ATTRIBUTED = ["product_view", "product_image_view", "add_to_cart", "wishlist_added", "cart_viewed", "checkout_started", "purchase_completed", "coupon_applied"];
  var BLOCKED_KEYS = /^(email|e_mail|phone|mobile|name|full_name|first_name|last_name|address|address_line|pincode|zip|password|card|card_number|cvv|upi|user_id|customer_id)$/i;
  var queue = [];
  var scriptLoaded = false;
  var enabled = !!(cfg.siteId && cfg.scriptUrl);
  var debug = cfg.debug === "true";

  function read(store, key) { try { return window[store].getItem(key); } catch (e) { return null; } }
  function write(store, key, value) { try { window[store].setItem(key, value); } catch (e) {} }
  function remove(store, key) { try { window[store].removeItem(key); } catch (e) {} }
  function uid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return "xxxxxxxxxxxx4xxxyxxxxxxxxxxxxxxx".replace(/[xy]/g, function (c) { var r = Math.random() * 16 | 0; return (c === "x" ? r : (r & 3 | 8)).toString(16); });
  }
  function json(store, key) { try { return JSON.parse(read(store, key) || "null"); } catch (e) { return null; } }

  function consent() { return read("localStorage", CONSENT_KEY); }

  function visitorId() {
    var id = read("localStorage", "zl_vid");
    if (!id) { id = uid(); write("localStorage", "zl_vid", id); }
    return id;
  }

  function scrub(value, depth) {
    if (depth > 3 || value === null || value === undefined) return value;
    if (Array.isArray(value)) return value.slice(0, 50).map(function (v) { return scrub(v, depth + 1); });
    if (typeof value === "object") {
      var out = {};
      Object.keys(value).forEach(function (k) { if (!BLOCKED_KEYS.test(k)) out[k] = scrub(value[k], depth + 1); });
      return out;
    }
    if (typeof value === "string") {
      if (/\S+@\S+\.\S+/.test(value) || /\d{7,}/.test(value)) return "[redacted]";
      return value.slice(0, 200);
    }
    return value;
  }

  function session() {
    var now = Date.now();
    var s = json("localStorage", "zl_session");
    var events = [];
    if (s && now - s.last > SESSION_TIMEOUT) {
      events.push(["session_end", { ended_session_id: s.id, duration_seconds: Math.round((s.last - s.start) / 1000), page_count: s.pages }]);
      s = null;
    }
    if (!s) {
      s = { id: uid(), start: now, last: now, pages: 0 };
      events.push(["session_start", { landing_page_type: document.body.dataset.page || "other", referrer_domain: document.referrer ? new URL(document.referrer).hostname : "direct" }]);
      remove("sessionStorage", "zl_attr");
      remove("sessionStorage", "zl_promo");
    }
    s.last = now;
    write("localStorage", "zl_session", JSON.stringify(s));
    return { session: s, events: events };
  }

  function touch(pageView) {
    var s = json("localStorage", "zl_session");
    if (!s) return;
    s.last = Date.now();
    if (pageView) s.pages += 1;
    write("localStorage", "zl_session", JSON.stringify(s));
  }

  function enrich(name, props) {
    var s = json("localStorage", "zl_session") || {};
    var base = {
      anonymous_id: visitorId(),
      session_id: s.id,
      page_type: document.body.dataset.page || "other",
      page_path: location.pathname,
      store: "loomora_fashion",
      ts: new Date().toISOString()
    };
    var attr = json("sessionStorage", "zl_attr");
    if (attr && ATTRIBUTED.indexOf(name) > -1) {
      base.attributed_banner_id = attr.banner_id;
      base.attributed_campaign = attr.campaign;
    }
    var promo = json("sessionStorage", "zl_promo");
    if (promo && (name === "add_to_cart" || name === "product_view" || name === "purchase_completed")) {
      base.after_promotion = promo.promotion_id;
    }
    return scrub(Object.assign(base, props || {}), 0);
  }

  function deliver(name, payload) {
    var real = window.zLens;
    if (real && typeof real.track === "function") {
      try { real.track(name, payload); } catch (e) { if (debug) console.warn("[zLens] track failed", e); }
      return true;
    }
    return false;
  }

  function flush() {
    while (queue.length) {
      var item = queue[0];
      if (!deliver(item[0], item[1])) return;
      queue.shift();
    }
  }

  function loadScript() {
    if (!enabled || scriptLoaded) return;
    scriptLoaded = true;
    var s = document.createElement("script");
    s.src = cfg.scriptUrl;
    s.defer = true;
    s.setAttribute("data-site-id", cfg.siteId);
    s.onload = function () { flush(); setTimeout(flush, 500); };
    s.onerror = function () { if (debug) console.warn("[zLens] script failed to load from", cfg.scriptUrl); };
    document.head.appendChild(s);
  }

  function track(name, props) {
    var state = consent();
    if (state === "denied") return;
    if (name === "banner_clicked" && props) {
      write("sessionStorage", "zl_attr", JSON.stringify({ banner_id: props.banner_id, campaign: props.campaign }));
    }
    if (name === "promotion_viewed" && props) {
      write("sessionStorage", "zl_promo", JSON.stringify({ promotion_id: props.promotion_id }));
    }
    var payload = enrich(name, props);
    if (debug) console.info("[zLens]", name, payload);
    if (!enabled) return;
    if (state !== "granted") { if (queue.length < 100) queue.push([name, payload]); return; }
    if (!deliver(name, payload)) { if (queue.length < 100) queue.push([name, payload]); }
  }

  function setConsent(granted) {
    write("localStorage", CONSENT_KEY, granted ? "granted" : "denied");
    if (granted) { loadScript(); flush(); } else { queue = []; }
    var el = document.getElementById("consent");
    if (el) el.classList.remove("show");
  }

  function boot() {
    var started = session();
    touch(true);
    started.events.forEach(function (e) { track(e[0], e[1]); });
    track("page_view", { title: document.title.replace(/\s*\|.*$/, "") });
    var server = document.getElementById("zl-events");
    if (server) {
      try { JSON.parse(server.textContent).forEach(function (e) { track(e.name, e.props); }); } catch (e) {}
    }
    if (consent() === "granted") loadScript();
    if (!consent() && (enabled || debug)) {
      var el = document.getElementById("consent");
      if (el) el.classList.add("show");
    }
    window.addEventListener("pagehide", function () { touch(false); });
  }

  window.Loomora = window.Loomora || {};
  window.Loomora.track = track;
  window.Loomora.setConsent = setConsent;
  window.Loomora.consent = consent;
  window.Loomora.openConsent = function () { var el = document.getElementById("consent"); if (el) el.classList.add("show"); };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
