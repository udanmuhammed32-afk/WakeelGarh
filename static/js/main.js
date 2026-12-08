// LexChamber - shared JavaScript (vanilla, no frameworks).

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
