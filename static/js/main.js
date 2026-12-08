// LexChamber - shared JavaScript (vanilla, no frameworks).

document.addEventListener("DOMContentLoaded", function () {
  // Auto-hide success/info messages after 5 seconds. Errors stay visible.
  document.querySelectorAll(".alert-success, .alert-info").forEach(function (alert) {
    setTimeout(function () {
      if (window.bootstrap) {
        window.bootstrap.Alert.getOrCreateInstance(alert).close();
      }
    }, 5000);
  });

  // Ask for confirmation on any form marked with data-confirm="Message".
  // Other modules can reuse this for delete forms.
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm(form.dataset.confirm)) {
        event.preventDefault();
      }
    });
  });
});
