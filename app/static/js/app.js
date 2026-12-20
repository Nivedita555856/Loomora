(function () {
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var track = function (name, props) { if (window.Loomora && window.Loomora.track) window.Loomora.track(name, props); };

  function toast(message, kind, link) {
    var box = $("#toasts");
    if (!box) return;
    var el = document.createElement("div");
    el.className = "toast" + (kind === "error" ? " error" : "");
    var text = document.createElement("span");
    text.textContent = message;
    el.appendChild(text);
    if (link) {
      var a = document.createElement("a");
      a.href = link.href;
      a.textContent = link.label;
      el.appendChild(a);
    }
    box.appendChild(el);
    setTimeout(function () { el.style.opacity = "0"; el.style.transition = "opacity .3s"; }, 4200);
    setTimeout(function () { el.remove(); }, 4600);
  }

  function setCartCount(n) {
    $$("[data-cart-count]").forEach(function (el) { el.textContent = n; el.dataset.count = n; });
  }

  document.body.addEventListener("toast", function (e) {
    (e.detail.value || []).forEach(function (t) {
      var isAdd = t.message.indexOf("Added to bag") === 0;
      toast(t.message, t.kind, isAdd ? { href: "/cart", label: "View bag" } : null);
    });
  });
  document.body.addEventListener("cartCount", function (e) { setCartCount(e.detail.value); });
  document.body.addEventListener("wishCount", function (e) {
    $$("[data-wish-count]").forEach(function (el) { el.textContent = e.detail.value; el.dataset.count = e.detail.value; });
  });
  document.body.addEventListener("zlens", function (e) {
    (e.detail.value || []).forEach(function (ev) { track(ev.name, ev.props); });
  });

  $$(".toast[data-flash]").forEach(function (el) {
    setTimeout(function () { el.style.opacity = "0"; el.style.transition = "opacity .3s"; }, 4200);
    setTimeout(function () { el.remove(); }, 4600);
  });

  document.addEventListener("click", function (e) {
    var open = e.target.closest("[data-open]");
    if (open) { var d = document.getElementById(open.dataset.open); if (d) d.classList.add("open"); }
    var close = e.target.closest("[data-close]");
    if (close) { var c = document.getElementById(close.dataset.close); if (c) c.classList.remove("open"); }
  });

  function initHero() {
    var hero = $("[data-hero]");
    if (!hero) return;
    var slides = $$(".hero-slide", hero);
    var dots = $$(".hero-dots button", hero);
    if (slides.length < 2) return;
    var index = 0;
    var timer;
    function show(i) {
      index = (i + slides.length) % slides.length;
      slides.forEach(function (s, k) { s.classList.toggle("active", k === index); s.setAttribute("aria-hidden", k === index ? "false" : "true"); });
      dots.forEach(function (d, k) { d.classList.toggle("active", k === index); });
      hero.style.color = slides[index].dataset.text || "";
      if (heroVisible) observeBanner(slides[index], true);
    }
    function start() { stop(); timer = setInterval(function () { show(index + 1); }, 6500); }
    function stop() { if (timer) clearInterval(timer); }
    dots.forEach(function (d, k) { d.addEventListener("click", function () { show(k); start(); }); });
    var prev = $("[data-hero-prev]", hero), next = $("[data-hero-next]", hero);
    if (prev) prev.addEventListener("click", function () { show(index - 1); start(); });
    if (next) next.addEventListener("click", function () { show(index + 1); start(); });
    hero.addEventListener("mouseenter", stop);
    hero.addEventListener("mouseleave", start);
    show(0);
    start();
  }

  var seenBanners = {};
  var heroVisible = false;
  function bannerProps(el) {
    return { banner_id: el.dataset.zlBanner, campaign: el.dataset.campaign, placement: el.dataset.placement, position: Number(el.dataset.position || 0) };
  }
  function observeBanner(el, force) {
    if (!el || seenBanners[el.dataset.zlBanner]) return;
    if (force) { seenBanners[el.dataset.zlBanner] = true; track("banner_viewed", bannerProps(el)); }
  }

  var observer = "IntersectionObserver" in window ? new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (!entry.isIntersecting) return;
      var el = entry.target;
      observer.unobserve(el);
      if (el.hasAttribute("data-hero")) {
        heroVisible = true;
        observeBanner($(".hero-slide.active", el) || $(".hero-slide", el), true);
      } else if (el.dataset.zlBanner) {
        observeBanner(el, true);
      } else if (el.dataset.zlCoupon) {
        track("coupon_viewed", { coupon_code: el.dataset.zlCoupon, placement: el.dataset.placement || document.body.dataset.page });
      }
    });
  }, { threshold: 0.5 }) : null;

  function scanObservables(root) {
    if (!observer) return;
    $$("[data-hero], [data-zl-banner]:not(.hero-slide), [data-zl-coupon]", root).forEach(function (el) {
      if (el.dataset.zlObserved) return;
      el.dataset.zlObserved = "1";
      observer.observe(el);
    });
  }

  document.addEventListener("click", function (e) {
    var banner = e.target.closest("[data-zl-banner]");
    if (banner) track("banner_clicked", bannerProps(banner));
    var promo = e.target.closest("[data-zl-promotion]");
    if (promo) track("promotion_clicked", { promotion_id: promo.dataset.zlPromotion, offer_type: promo.dataset.offerType, placement: document.body.dataset.page });
    var copy = e.target.closest("[data-copy]");
    if (copy) {
      e.preventDefault();
      var code = copy.dataset.copy;
      var done = function () { toast("Copied " + code + ". Paste it in your bag."); };
      if (navigator.clipboard) navigator.clipboard.writeText(code).then(done, done); else done();
      track("coupon_copied", { coupon_code: code });
    }
  });

  function pad(n) { return String(n).padStart(2, "0"); }
  function initCountdowns() {
    var els = $$("[data-countdown]");
    if (!els.length) return;
    function tick() {
      var now = Date.now();
      els.forEach(function (el) {
        var end = new Date(el.dataset.countdown).getTime();
        var left = Math.max(0, Math.floor((end - now) / 1000));
        var d = Math.floor(left / 86400), h = Math.floor(left % 86400 / 3600), m = Math.floor(left % 3600 / 60), s = left % 60;
        var parts = $$(".t span", el);
        if (parts.length === 4) {
          parts[0].textContent = pad(d) + "d"; parts[1].textContent = pad(h) + "h"; parts[2].textContent = pad(m) + "m"; parts[3].textContent = pad(s) + "s";
        } else {
          el.textContent = (d ? d + "d " : "") + pad(h) + ":" + pad(m) + ":" + pad(s);
        }
        if (left === 0 && !el.dataset.ended) { el.dataset.ended = "1"; var lbl = el.closest("[data-deal]"); if (lbl) lbl.classList.add("ended"); }
      });
    }
    tick();
    setInterval(tick, 1000);
  }

  function initFilters() {
    var form = $("#filter-form");
    if (!form) return;
    $$("input[type=checkbox], input[type=radio]", form).forEach(function (input) {
      input.addEventListener("change", function () { form.requestSubmit(); });
    });
    form.addEventListener("submit", function () {
      var data = new FormData(form);
      track("filter_applied", {
        sizes: data.getAll("size"), colors: data.getAll("color"), category: data.get("cat") || null,
        min_price: data.get("min_price") || null, max_price: data.get("max_price") || null
      });
    });
    var sort = $("#sort-select");
    if (sort) sort.addEventListener("change", function () {
      track("sort_applied", { sort: sort.value });
      var target = new URL(location.href);
      target.searchParams.set("sort", sort.value);
      target.searchParams.delete("page");
      location.href = target.toString();
    });
  }

  function initProduct() {
    var root = $("[data-pdp]");
    if (!root) return;
    var gallery = JSON.parse($("#gallery-data").textContent);
    var stock = JSON.parse($("#stock-data").textContent);
    var productId = root.dataset.productId;
    var form = $("#add-form");
    var colorInput = $("input[name=color]", form);
    var sizeInput = $("input[name=size]", form);
    var mainImg = $("#main-image");
    var thumbs = $("#thumbs");
    var note = $("#stock-note");
    var colorLabel = $("#color-label");
    var addBtn = $("#add-btn");

    function renderGallery(color) {
      var imgs = gallery[color] || [];
      thumbs.innerHTML = "";
      imgs.forEach(function (img, i) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = i === 0 ? "active" : "";
        b.setAttribute("aria-label", "View image " + (i + 1));
        b.innerHTML = '<img src="' + img.url + '" alt="">';
        b.addEventListener("click", function () {
          mainImg.src = img.url; mainImg.alt = img.alt;
          $$("button", thumbs).forEach(function (x) { x.classList.remove("active"); });
          b.classList.add("active");
          track("product_image_view", { product_id: Number(productId), image_index: i + 1, color: color });
        });
        thumbs.appendChild(b);
      });
      if (imgs[0]) { mainImg.src = imgs[0].url; mainImg.alt = imgs[0].alt; }
    }

    function refreshSizes() {
      var color = colorInput.value;
      $$(".size-opt", root).forEach(function (btn) {
        var qty = stock[btn.dataset.size + "|" + color];
        var available = qty !== undefined && qty > 0;
        btn.disabled = !available;
        if (!available && btn.dataset.size === sizeInput.value) { sizeInput.value = ""; btn.classList.remove("active"); }
      });
      updateNote();
    }

    function updateNote() {
      var qty = stock[sizeInput.value + "|" + colorInput.value];
      if (!sizeInput.value) { note.textContent = ""; note.className = "stock-note"; return; }
      if (qty <= 5) { note.textContent = "Only " + qty + " left in " + sizeInput.value + ", " + colorInput.value; note.className = "stock-note danger"; }
      else { note.textContent = "In stock: " + sizeInput.value + ", " + colorInput.value; note.className = "stock-note success"; }
      var qInput = $("input[name=quantity]", form);
      qInput.max = Math.min(10, qty || 1);
      if (Number(qInput.value) > Number(qInput.max)) qInput.value = qInput.max;
    }

    $$(".color-opt", root).forEach(function (btn) {
      btn.addEventListener("click", function () {
        $$(".color-opt", root).forEach(function (x) { x.classList.remove("active"); x.setAttribute("aria-pressed", "false"); });
        btn.classList.add("active");
        btn.setAttribute("aria-pressed", "true");
        colorInput.value = btn.dataset.color;
        colorLabel.textContent = btn.dataset.color;
        renderGallery(btn.dataset.color);
        refreshSizes();
        var url = new URL(location.href);
        url.searchParams.set("color", btn.dataset.color);
        history.replaceState(null, "", url.toString());
      });
    });
    $$(".size-opt", root).forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (btn.disabled) return;
        $$(".size-opt", root).forEach(function (x) { x.classList.remove("active"); });
        btn.classList.add("active");
        sizeInput.value = btn.dataset.size;
        updateNote();
      });
    });
    $$("[data-qty]", root).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var input = $("input[name=quantity]", form);
        var max = Number(input.max || 10);
        input.value = Math.max(1, Math.min(max, Number(input.value || 1) + Number(btn.dataset.qty)));
      });
    });
    form.addEventListener("htmx:confirm", function (e) {
      if (e.detail.elt !== form) return;
      if (!sizeInput.value) { e.preventDefault(); note.textContent = "Please select a size."; note.className = "stock-note danger"; $(".size-options", root).scrollIntoView({ block: "center", behavior: "smooth" }); }
    });
    form.addEventListener("submit", function (e) {
      if (!sizeInput.value) { e.preventDefault(); note.textContent = "Please select a size."; note.className = "stock-note danger"; }
    });
    renderGallery(colorInput.value);
    refreshSizes();
    if (addBtn) addBtn.disabled = false;
  }

  function initSearch() {
    $$("[data-search]").forEach(function (wrap) {
      var input = $("input", wrap);
      var box = $(".suggest", wrap);
      if (!input || !box) return;
      document.addEventListener("click", function (e) { if (!wrap.contains(e.target)) box.innerHTML = ""; });
      input.addEventListener("keydown", function (e) { if (e.key === "Escape") box.innerHTML = ""; });
    });
  }

  function initCheckout() {
    var form = $("#checkout-form");
    if (!form) return;
    form.addEventListener("submit", function () {
      var btn = $("#place-order");
      if (btn) { setTimeout(function () { btn.disabled = true; btn.textContent = "Placing your order…"; }, 0); }
    });
  }

  document.body.addEventListener("htmx:afterSettle", function (e) { scanObservables(e.target); });
  document.body.addEventListener("htmx:responseError", function () { toast("Something went wrong. Please try again.", "error"); });
  document.body.addEventListener("htmx:sendError", function () { toast("You seem to be offline. Please check your connection.", "error"); });

  initHero();
  initCountdowns();
  initFilters();
  initProduct();
  initSearch();
  initCheckout();
  scanObservables(document);
})();

(function () {
  function send(name, props) { if (window.Loomora && window.Loomora.track) window.Loomora.track(name, props); }
  document.addEventListener("click", function (e) {
    var chip = e.target.closest("[data-vibe]");
    if (chip) {
      document.querySelectorAll("[data-vibe]").forEach(function (c) { c.classList.toggle("active", c === chip); });
    }
    var card = e.target.closest("[data-reco] .card a");
    if (card) {
      var box = card.closest("[data-reco]");
      var title = card.closest(".card").querySelector(".card-title");
      var cards = Array.prototype.slice.call(box.querySelectorAll(".card"));
      send("recommendation_clicked", { widget: box.getAttribute("data-reco"), product_name: title ? title.textContent.trim() : "", position: cards.indexOf(card.closest(".card")) + 1 });
    }
  });
})();
