/* Qarjy — UI behaviour (vanilla JS, no dependencies) */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const NBSP = " ";
  const fmt = (v) => {
    const n = Math.round(Math.abs(v));
    return (v < 0 ? "−" : "") + n.toString().replace(/\B(?=(\d{3})+(?!\d))/g, NBSP) + NBSP + "₸";
  };
  const compact = (v) => {
    const a = Math.abs(v);
    if (a >= 1e6) return (v / 1e6).toFixed(1).replace(".0", "").replace(".", ",") + " млн";
    if (a >= 1e3) return Math.round(v / 1e3) + " тыс";
    return String(Math.round(v));
  };

  /* ── Theme ───────────────────────────────────────────────────────── */
  const themeBtn = $("#theme-toggle");
  const syncThemeIcon = () => {
    if (!themeBtn) return;
    const dark = document.documentElement.dataset.theme === "dark";
    themeBtn.querySelector(".msr").textContent = dark ? "light_mode" : "dark_mode";
  };
  syncThemeIcon();
  themeBtn?.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    const apply = () => {
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem("qarjy-theme", next); } catch (e) { /* private mode */ }
      syncThemeIcon();
      drawCharts();
    };
    if (document.startViewTransition) document.startViewTransition(apply); else apply();
  });

  /* ── Top bar elevation on scroll ─────────────────────────────────── */
  const onScroll = () => document.body.classList.toggle("scrolled", window.scrollY > 4);
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* ── Ripple ──────────────────────────────────────────────────────── */
  document.addEventListener("pointerdown", (e) => {
    const el = e.target.closest(".btn, .fab, .icon-btn, .chip, .rail-item .indicator, .page-num, .list-item");
    if (!el || el.matches("[aria-disabled='true']")) return;
    const host = el;
    const r = host.getBoundingClientRect();
    const size = Math.max(r.width, r.height) * 2.2;
    const dot = document.createElement("span");
    dot.className = "ripple";
    dot.style.width = dot.style.height = size + "px";
    dot.style.left = e.clientX - r.left - size / 2 + "px";
    dot.style.top = e.clientY - r.top - size / 2 + "px";
    if (getComputedStyle(host).position === "static") host.style.position = "relative";
    host.style.overflow = "hidden";
    host.appendChild(dot);
    dot.addEventListener("animationend", () => dot.remove());
  });

  /* ── Snackbars ───────────────────────────────────────────────────── */
  const hideSnack = (s) => { s.classList.add("hide"); s.addEventListener("animationend", () => s.remove(), { once: true }); };
  $$(".snackbar").forEach((s, i) => {
    const t = setTimeout(() => hideSnack(s), (s.classList.contains("error") ? 9000 : 5000) + i * 400);
    s.querySelector("[data-dismiss]")?.addEventListener("click", () => { clearTimeout(t); hideSnack(s); });
  });
  const toast = (text, kind = "error") => {
    const host = $(".snackbar-host");
    const s = document.createElement("div");
    s.className = "snackbar " + kind;
    s.setAttribute("role", "alert");
    s.innerHTML = `<span class="msr lead fill">${kind === "error" ? "error" : "check_circle"}</span><span class="text"></span>`;
    s.querySelector(".text").textContent = text;
    host.appendChild(s);
    setTimeout(() => hideSnack(s), 5000);
  };

  /* ── Delete confirmation dialog ──────────────────────────────────── */
  const dialog = $("#confirm-dialog");
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-delete]");
    if (!btn) return;
    e.preventDefault();
    e.stopPropagation();
    $("#confirm-form").action = btn.dataset.delete;
    $("#cd-title").textContent = btn.dataset.title || "Удалить?";
    $("#cd-text").textContent = btn.dataset.text || "";
    if (dialog.showModal) dialog.showModal();
    else if (confirm(btn.dataset.text)) $("#confirm-form").submit();
  });
  dialog?.querySelector("[data-close]")?.addEventListener("click", () => dialog.close());
  dialog?.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });

  /* ── Clickable list rows ─────────────────────────────────────────── */
  document.addEventListener("click", (e) => {
    const row = e.target.closest(".list-item[data-href]");
    if (!row || e.target.closest("a, button, form")) return;
    window.location.href = row.dataset.href;
  });

  /* ── Keyboard: "/" focuses search ────────────────────────────────── */
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
      e.preventDefault();
      $(".searchbar input")?.focus();
    }
  });

  /* ── Filters: auto-submit on change ──────────────────────────────── */
  $$("[data-autosubmit]").forEach((el) => el.addEventListener("change", () => el.form.requestSubmit ? el.form.requestSubmit() : el.form.submit()));

  /* ── Transaction form: type ↔ categories ─────────────────────────── */
  const catBox = $("#category-choices");
  if (catBox) {
    const applyType = () => {
      const type = $("input[name='type']:checked")?.value || "expense";
      $$(".choice[data-type]", catBox).forEach((c) => {
        const show = c.dataset.type === type;
        c.hidden = !show;
        const input = c.querySelector("input");
        if (!show && input.checked) input.checked = false;
      });
    };
    $$("input[name='type']").forEach((r) => r.addEventListener("change", applyType));
    applyType();
  }

  /* auto-width for the big amount input */
  const heroAmount = $(".amount-hero input");
  if (heroAmount && !(window.CSS && CSS.supports("field-sizing", "content"))) {
    const fit = () => (heroAmount.style.width = Math.max(1.4, heroAmount.value.length + 0.4) + "ch");
    heroAmount.addEventListener("input", fit); fit();
  }

  /* quick date chips */
  $$("[data-date-offset]").forEach((b) => b.addEventListener("click", () => {
    const d = new Date();
    d.setDate(d.getDate() + Number(b.dataset.dateOffset));
    const iso = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    const input = $("#f-date");
    input.value = iso;
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }));

  /* quick fill chips (budgets) */
  $$("[data-fill]").forEach((b) => b.addEventListener("click", () => {
    const input = $(b.dataset.fill);
    input.value = b.dataset.value;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.focus();
  }));

  /* ── Live previews (category / account forms) ────────────────────── */
  const pvName = (v, fallback) => $$("[data-pv-name]").forEach((n) => (n.textContent = v.trim() || fallback));
  $$("[data-preview]").forEach((el) => {
    const kind = el.dataset.preview;
    const handler = () => {
      if (kind === "name") pvName(el.value, "Название");
      if (kind === "icon" && el.checked) { const i = $("[data-pv-icon]"); if (i) i.textContent = el.value; }
      if (kind === "color" && el.checked) {
        $("[data-pv-avatar]")?.style.setProperty("--c", el.value);
        const dot = $("[data-pv-dot]"); if (dot) dot.style.background = el.value;
        $("#acc-preview")?.style.setProperty("--c", el.value);
      }
      if (kind === "kind" && el.checked) {
        const i = $("[data-pv-kind-icon]"); if (i) i.textContent = el.dataset.icon;
        const l = $("[data-pv-kind]"); if (l) l.textContent = el.dataset.label;
      }
      if (kind === "balance") {
        const n = parseFloat(el.value.replace(/[\s  ]/g, "").replace(",", "."));
        const b = $("[data-pv-balance]"); if (b) b.textContent = isNaN(n) ? "0" + NBSP + "₸" : fmt(n);
      }
    };
    el.addEventListener(el.type === "radio" ? "change" : "input", handler);
  });

  /* ── User menu: close on outside click / Esc ─────────────────────── */
  document.addEventListener("click", (e) => {
    $$("details.user-menu[open], details.more-filters[open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; });
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") $$("details[open]").forEach((d) => (d.open = false)); });

  /* ── Demo login buttons ──────────────────────────────────────────── */
  $$("[data-login]").forEach((b) => b.addEventListener("click", () => {
    const email = $("#f-email"), pw = $("#f-password");
    email.value = b.dataset.login; pw.value = b.dataset.password;
    email.form.requestSubmit ? email.form.requestSubmit() : email.form.submit();
  }));

  /* ── Client-side validation (server validates again) ─────────────── */
  const messages = {
    valueMissing: "Обязательное поле",
    tooShort: (el) => `Минимум ${el.minLength} символа`,
    tooLong: (el) => `Максимум ${el.maxLength} символов`,
    rangeUnderflow: "Дата слишком ранняя",
    badInput: "Введите корректное значение",
  };
  const checkAmount = (el) => {
    const raw = el.value.replace(/[\s  ₸]/g, "").replace(",", ".");
    if (!raw) return el.required ? "Обязательное поле" : "";
    if (!/^-?\d+(\.\d{1,2})?$/.test(raw)) {
      return /^-?\d+\.\d{3,}$/.test(raw) ? "Не больше двух знаков после запятой" : "Введите число, например 12500 или 990,50";
    }
    const n = parseFloat(raw);
    if (n < 0 && !el.hasAttribute("data-allow-negative")) return "Сумма не может быть отрицательной";
    if (n === 0 && !el.hasAttribute("data-allow-zero")) return "Сумма должна быть больше нуля";
    if (Math.abs(n) > 1e9) return "Максимум 1 000 000 000 ₸";
    return "";
  };
  const fieldError = (el) => {
    if (el.dataset.type === "amount") return checkAmount(el);
    if (el.type === "checkbox") return el.required && !el.checked ? "Подтвердите согласие" : "";
    if (el.dataset.match) {
      const other = $(el.dataset.match);
      if (other && other.value && el.value !== other.value) return "Пароли не совпадают";
      if (other && other.value && !el.value) return "Повторите пароль";
      return "";
    }
    if (el.dataset.type === "password") {
      if (!el.value) return el.required ? "Обязательное поле" : "";
      if (el.value.length < 6) return "Минимум 6 символов";
      if (!/[A-Za-zА-Яа-яЁё]/.test(el.value) || !/\d/.test(el.value)) return "Нужны буквы и цифры";
      return "";
    }
    if (el.type === "email" && el.value.trim() && !/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(el.value.trim())) return "Введите email в формате name@example.com";
    if (el.type === "radio") {
      const group = el.form.querySelectorAll(`input[name="${el.name}"]`);
      const anyVisible = Array.from(group).some((r) => !r.closest("[hidden]"));
      if (el.required && anyVisible && !Array.from(group).some((r) => r.checked)) {
        return el.name === "category_id" ? "Выберите категорию" : el.name === "account_id" ? "Выберите счёт" : "Выберите вариант";
      }
      return "";
    }
    if (el.value.trim() === "" && el.required) return "Обязательное поле";
    if (el.value && el.value.trim().length < (el.minLength > 0 ? el.minLength : 0)) return messages.tooShort(el);
    for (const key of Object.keys(messages)) {
      if (el.validity[key]) return typeof messages[key] === "function" ? messages[key](el) : messages[key];
    }
    return "";
  };
  const showError = (el, msg) => {
    const wrap = el.closest("[data-field]");
    if (!wrap) return;
    wrap.classList.toggle("invalid", !!msg);
    const m = wrap.querySelector(".field-error .msg");
    if (m) m.textContent = msg;
    if (el.type !== "radio") el.setAttribute("aria-invalid", msg ? "true" : "false");
  };
  $$("form[data-validate]").forEach((form) => {
    const fields = $$("input:not([type=hidden]), textarea, select", form).filter((el) => el.name && el.name !== "type" && el.name !== "is_active" && el.name !== "role");
    fields.forEach((el) => {
      const evt = el.type === "radio" || el.type === "checkbox" ? "change" : "blur";
      el.addEventListener(evt, () => showError(el, fieldError(el)));
      el.addEventListener("input", () => { if (el.closest(".invalid")) showError(el, fieldError(el)); });
    });
    form.addEventListener("submit", (e) => {
      let first = null;
      const seen = new Set();
      fields.forEach((el) => {
        if (el.type === "radio") { if (seen.has(el.name)) return; seen.add(el.name); }
        const msg = fieldError(el);
        showError(el, msg);
        if (msg && !first) first = el;
      });
      if (first) {
        e.preventDefault();
        toast("Проверьте выделенные поля формы");
        first.closest("[data-field]")?.scrollIntoView({ behavior: "smooth", block: "center" });
        if (first.type !== "radio") first.focus({ preventScroll: true });
      } else {
        const btn = form.querySelector("button[type=submit]");
        if (btn) { btn.disabled = true; btn.style.opacity = ".7"; }
      }
    });
  });

  /* ── Budget rings ────────────────────────────────────────────────── */
  requestAnimationFrame(() => setTimeout(() => {
    $$(".budget-ring .val").forEach((c) => (c.style.strokeDashoffset = c.dataset.offset));
  }, 60));

  /* ── Count-up for big numbers ────────────────────────────────────── */
  $$("[data-count]").forEach((el) => {
    const target = parseFloat(el.dataset.count);
    if (!isFinite(target) || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const final = el.textContent;
    const t0 = performance.now(), dur = 900;
    const step = (t) => {
      const p = Math.min(1, (t - t0) / dur);
      const eased = 1 - Math.pow(1 - p, 4);
      el.textContent = p < 1 ? fmt(target * eased) : final;
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });

  /* ── Charts (pure SVG) ───────────────────────────────────────────── */
  const dataEl = $("#chart-data");
  const data = dataEl ? JSON.parse(dataEl.textContent) : null;
  let tip;
  const tooltip = (html, x, y) => {
    if (!tip) { tip = document.createElement("div"); tip.className = "chart-tooltip"; document.body.appendChild(tip); }
    if (!html) { tip.classList.remove("show"); return; }
    tip.innerHTML = html;
    tip.style.left = Math.min(x + 14, innerWidth - tip.offsetWidth - 8) + "px";
    tip.style.top = y - tip.offsetHeight - 12 + "px";
    tip.classList.add("show");
  };
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const NS = "http://www.w3.org/2000/svg";
  const svgEl = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };

  function drawBars() {
    const host = $("#bar-chart");
    if (!host || !data) return;
    host.innerHTML = "";
    const W = Math.max(host.clientWidth, 280), H = 220, pad = { l: 56, r: 8, t: 12, b: 28 };
    const s = data.series;
    const max = Math.max(1, ...s.map((d) => Math.max(d.income, d.expense)));
    const nice = (() => { const p = Math.pow(10, Math.floor(Math.log10(max))); return Math.ceil(max / p / 2) * 2 * p; })();
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, height: H });
    const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    const grid = svgEl("g", { class: "grid" }), axis = svgEl("g", { class: "axis" });
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + ih - (ih * i) / 4;
      grid.appendChild(svgEl("line", { x1: pad.l, x2: W - pad.r, y1: y, y2: y }));
      const t = svgEl("text", { x: pad.l - 10, y: y + 4, "text-anchor": "end" });
      t.textContent = compact((nice * i) / 4);
      axis.appendChild(t);
    }
    svg.append(grid, axis);
    const band = iw / s.length, bw = Math.min(22, band / 3.4), gap = 4;
    const colors = [css("--g-blue"), css("--gemini-3")];
    s.forEach((d, i) => {
      const cx = pad.l + band * i + band / 2;
      const g = svgEl("g", { class: "bar-group" });
      [["income", -1], ["expense", 1]].forEach(([k, dir], j) => {
        const h = (d[k] / nice) * ih;
        const x = cx + (dir < 0 ? -bw - gap / 2 : gap / 2);
        const r = Math.min(bw / 2, h);
        const y = pad.t + ih - h;
        const path = h > 0
          ? `M${x},${pad.t + ih} V${y + r} a${r},${r} 0 0 1 ${r},${-r} h${bw - 2 * r} a${r},${r} 0 0 1 ${r},${r} V${pad.t + ih} Z`
          : "";
        const p = svgEl("path", { d: path, fill: colors[j], class: "bar" });
        p.style.transformOrigin = `0 ${pad.t + ih}px`;
        p.animate([{ transform: "scaleY(0)" }, { transform: "scaleY(1)" }],
          { duration: 700, delay: i * 60 + j * 40, easing: "cubic-bezier(.05,.7,.1,1)", fill: "backwards" });
        g.appendChild(p);
      });
      const hit = svgEl("rect", { x: cx - band / 2, y: pad.t, width: band, height: ih, fill: "transparent" });
      hit.addEventListener("pointermove", (e) => tooltip(
        `<b>${d.label} ${d.key.slice(0, 4)}</b><br>Доходы: ${fmt(d.income)}<br>Расходы: ${fmt(d.expense)}<br>Итог: ${(d.income - d.expense >= 0 ? "+" : "") + fmt(d.income - d.expense)}`,
        e.clientX, e.clientY));
      hit.addEventListener("pointerleave", () => tooltip(null));
      hit.addEventListener("click", () => { location.href = "/dashboard?month=" + d.key; });
      hit.style.cursor = "pointer";
      g.appendChild(hit);
      const t = svgEl("text", { x: cx, y: H - 6, "text-anchor": "middle" });
      t.textContent = d.label;
      axis.appendChild(t);
      svg.appendChild(g);
    });
    host.appendChild(svg);
  }

  function drawDonut() {
    const host = $("#donut");
    if (!host || !data || !data.donut.length) return;
    host.querySelector("svg")?.remove();
    const total = data.donut.reduce((a, b) => a + b.value, 0);
    const R = 70, C = 2 * Math.PI * R;
    const svg = svgEl("svg", { viewBox: "0 0 180 180" });
    svg.appendChild(svgEl("circle", { cx: 90, cy: 90, r: R, stroke: css("--md-surface-container-high") }));
    let acc = 0;
    const gapLen = data.donut.length > 1 ? 2.5 : 0;
    data.donut.forEach((d, i) => {
      const len = (d.value / total) * C;
      const seg = svgEl("circle", {
        class: "seg", cx: 90, cy: 90, r: R, stroke: d.color,
        "stroke-dasharray": `${Math.max(0, len - gapLen)} ${C}`, "stroke-dashoffset": C,
      });
      const off = -acc;
      setTimeout(() => seg.setAttribute("stroke-dashoffset", off), 80 + i * 70);
      seg.addEventListener("pointermove", (e) => tooltip(`<b>${d.name}</b><br>${fmt(d.value)} · ${Math.round((d.value / total) * 100)}%`, e.clientX, e.clientY));
      seg.addEventListener("pointerleave", () => tooltip(null));
      svg.appendChild(seg);
      acc += len;
    });
    host.prepend(svg);
  }

  function drawCharts() { drawBars(); drawDonut(); }
  drawCharts();
  let rt;
  window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(drawBars, 150); });
})();
