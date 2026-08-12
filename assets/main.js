/* Lodestar Competition Counsel — front-end behavior (no dependencies) */
(function () {
  "use strict";

  // Mobile nav toggle
  var toggle = document.querySelector(".nav__toggle");
  var nav = document.querySelector(".nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("nav--open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    // Close menu when a link is chosen
    nav.querySelectorAll(".nav__links a").forEach(function (a) {
      a.addEventListener("click", function () { nav.classList.remove("nav--open"); });
    });
  }

  // Current year in footer(s)
  document.querySelectorAll("[data-year]").forEach(function (el) {
    el.textContent = new Date().getFullYear();
  });

  // Intake form — client-side only demo (no data is transmitted)
  var form = document.getElementById("intake-form");
  if (form) {
    var status = form.querySelector(".form__status");
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var name = (form.querySelector("#name") || {}).value || "";
      if (status) {
        status.style.color = "var(--success)";
        status.textContent =
          "Thank you" + (name ? ", " + name.split(" ")[0] : "") +
          ". This demo form does not transmit your message. To start a confidential" +
          " assessment, email intake@lodestarcounsel.example or call the number listed above.";
      }
      form.reset();
    });
  }
})();
