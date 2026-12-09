// WakeelGarh - shared JavaScript (vanilla, no frameworks).

document.addEventListener("DOMContentLoaded", function () {
  var bs = window.bootstrap;

  // ---- Toast notifications: show every Django message rendered by base.html.
  document.querySelectorAll(".lex-toast").forEach(function (el) {
    if (bs) {
      bs.Toast.getOrCreateInstance(el).show();
    } else {
      el.classList.add("show");
    }
  });

  // Older-style inline success/info alerts still fade out after 5 seconds.
  document.querySelectorAll(".alert-success.alert-dismissible, .alert-info.alert-dismissible").forEach(function (alert) {
    setTimeout(function () {
      if (bs) bs.Alert.getOrCreateInstance(alert).close();
    }, 5000);
  });

  // ---- Mobile sidebar.
  document.querySelectorAll("[data-lex-sidebar-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
      document.body.classList.toggle("lex-sidebar-open");
    });
  });
  document.querySelectorAll("[data-lex-sidebar-close]").forEach(function (el) {
    el.addEventListener("click", function () {
      document.body.classList.remove("lex-sidebar-open");
    });
  });

  // ---- Confirmation dialog for any form marked data-confirm="Message".
  var modalEl = document.getElementById("lexConfirmModal");
  var pendingForm = null;
  if (modalEl && bs) {
    var modal = bs.Modal.getOrCreateInstance(modalEl);
    document.getElementById("lexConfirmOk").addEventListener("click", function () {
      if (pendingForm) {
        var form = pendingForm;
        pendingForm = null;
        form.dataset.confirmed = "yes";
        modal.hide();
        if (form.requestSubmit) form.requestSubmit(); else form.submit();
      }
    });
    modalEl.addEventListener("hidden.bs.modal", function () { pendingForm = null; });
  }
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (form.dataset.confirmed === "yes") return;
      event.preventDefault();
      event.stopImmediatePropagation();
      if (modalEl && bs) {
        pendingForm = form;
        document.getElementById("lexConfirmMessage").textContent = form.dataset.confirm;
        var okButton = document.getElementById("lexConfirmOk");
        okButton.textContent = form.dataset.confirmButton || "Yes, continue";
        bs.Modal.getOrCreateInstance(modalEl).show();
      } else if (window.confirm(form.dataset.confirm)) {
        form.dataset.confirmed = "yes";
        form.submit();
      }
    });
  });

  // ---- Loading states: spinner on the submit button and a thin progress bar.
  var loader = document.getElementById("lexPageLoader");
  function startLoading() {
    if (loader) loader.classList.add("is-loading");
  }
  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (event.defaultPrevented || form.hasAttribute("data-no-loading")) return;
      startLoading();
      var button = event.submitter || form.querySelector("[type=submit]");
      if (button && button.classList.contains("btn")) {
        // Wait one tick so the button's own value is still sent with the form.
        setTimeout(function () {
          button.classList.add("is-loading");
          button.setAttribute("aria-busy", "true");
          button.insertAdjacentHTML("afterbegin", '<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>');
          button.disabled = true;
        }, 0);
      }
    });
  });
  document.querySelectorAll("a[href]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      var href = link.getAttribute("href");
      if (event.ctrlKey || event.metaKey || event.shiftKey || link.target === "_blank" ||
          link.hasAttribute("download") || !href || href.charAt(0) === "#" ||
          href.indexOf("mailto:") === 0 || link.dataset.bsToggle) return;
      startLoading();
    });
  });
  // Reset when the page is shown again from the browser's back/forward cache.
  window.addEventListener("pageshow", function () {
    if (loader) loader.classList.remove("is-loading");
  });

  // ---- Print buttons.
  document.querySelectorAll("[data-lex-print]").forEach(function (button) {
    button.addEventListener("click", function () { window.print(); });
  });
});

// ---- Theme switch (Light / Dark / System), saved in localStorage.
(function () {
  var media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

  function stored() {
    try { return localStorage.getItem("wg-theme") || "system"; } catch (e) { return "system"; }
  }

  function apply(choice) {
    var dark = choice === "dark" || (choice === "system" && media && media.matches);
    document.documentElement.setAttribute("data-bs-theme", dark ? "dark" : "light");
    document.documentElement.setAttribute("data-wg-theme", choice);
    var icon = choice === "dark" ? "bi-moon-stars" : choice === "light" ? "bi-sun" : "bi-circle-half";
    document.querySelectorAll("[data-wg-theme-icon]").forEach(function (el) {
      el.className = "bi " + icon;
    });
    document.querySelectorAll("[data-wg-theme-set]").forEach(function (el) {
      el.classList.toggle("active", el.getAttribute("data-wg-theme-set") === choice);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    apply(stored());
    document.querySelectorAll("[data-wg-theme-set]").forEach(function (el) {
      el.addEventListener("click", function () {
        var choice = el.getAttribute("data-wg-theme-set");
        try { localStorage.setItem("wg-theme", choice); } catch (e) {}
        apply(choice);
      });
    });
  });

  if (media && media.addEventListener) {
    media.addEventListener("change", function () {
      if (stored() === "system") apply("system");
    });
  }
})();

// ---- Notification bell: polls the server so new notifications appear without a reload.
(function () {
  var POLL_MS = 15000;

  function escapeHtml(text) {
    var div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function csrfToken() {
    var match = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  }

  function render(bell, data) {
    var badge = bell.querySelector("[data-wg-unread]");
    badge.textContent = data.unread_count > 99 ? "99+" : data.unread_count;
    badge.classList.toggle("d-none", !data.unread_count);
    var list = bell.querySelector("[data-wg-items]");
    if (!data.items.length) {
      list.innerHTML = '<div class="text-muted small p-3">No notifications yet.</div>';
      return;
    }
    list.innerHTML = data.items.map(function (n) {
      return '<a class="lex-bell-item' + (n.is_read ? "" : " is-unread") + '" href="' + escapeHtml(n.open_url) + '">' +
        '<i class="bi ' + escapeHtml(n.icon) + '" aria-hidden="true"></i>' +
        '<span class="min-w-0"><span class="d-block fw-semibold">' + escapeHtml(n.title) + "</span>" +
        (n.message ? '<span class="d-block small">' + escapeHtml(n.message) + "</span>" : "") +
        '<span class="d-block small text-muted">' + escapeHtml(n.when) + "</span></span></a>";
    }).join("");
  }

  function poll(bell) {
    fetch(bell.getAttribute("data-feed-url"), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (response) { return response.ok ? response.json() : null; })
      .then(function (data) { if (data) render(bell, data); })
      .catch(function () { /* offline: try again on the next tick */ });
  }

  document.addEventListener("DOMContentLoaded", function () {
    var bell = document.querySelector("[data-wg-notifications]");
    if (!bell || !window.fetch) return;
    poll(bell);
    setInterval(function () { if (!document.hidden) poll(bell); }, POLL_MS);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) poll(bell); });
    var readAll = bell.querySelector("[data-wg-read-all]");
    readAll.addEventListener("click", function () {
      fetch(bell.getAttribute("data-read-all-url"), {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-CSRFToken": csrfToken(), "X-Requested-With": "fetch" },
      }).then(function () { poll(bell); });
    });
  });
})();

/* Booking forms: clicking a free slot fills in the date and time fields. */
(function () {
  "use strict";
  document.addEventListener("click", function (event) {
    var slot = event.target.closest("[data-wg-slot]");
    if (!slot) return;
    var form = document.querySelector("[data-wg-booking-form]");
    if (!form) return;
    event.preventDefault();
    ["date", "start", "end"].forEach(function (key) {
      var input = form.querySelector('[data-wg-field="' + key + '"]');
      if (input) input.value = slot.getAttribute("data-" + key) || "";
    });
    document.querySelectorAll("[data-wg-slot].active").forEach(function (el) { el.classList.remove("active"); });
    slot.classList.add("active");
  });
})();
