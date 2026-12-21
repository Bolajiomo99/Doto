/* Small extras on top of pages that already work without JavaScript. */
(() => {
  "use strict";

  // Tell the server the time zone, so it can greet people and know what "today" is.
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  if (zone) {
    const secure = location.protocol === "https:" ? "; Secure" : "";
    document.cookie =
      `doto_tz=${encodeURIComponent(zone)}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
  }

  // The server sends a dialog already open. Upgrade it so focus stays inside.
  function openDialog() {
    const dialog = document.querySelector("dialog[open]");
    if (!dialog || dialog.matches(":modal")) return;
    dialog.close();
    dialog.showModal();
    const first =
      dialog.querySelector("[aria-invalid=true]") || dialog.querySelector("[autofocus]");
    if (first) first.focus();
    dialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      dialog.querySelector("[data-close]")?.click();
    });
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog && !dialog.dataset.keep) {
        dialog.querySelector("[data-close]")?.click();
      }
    });
  }

  function start() {
    openDialog();
    const toast = document.querySelector(".toast");
    if (toast) setTimeout(() => toast.classList.add("gone"), 10000);
    document.querySelectorAll("[data-js]").forEach((el) => (el.hidden = false));
    const wrong = document.querySelector("main [aria-invalid=true]");
    if (wrong && !document.querySelector("dialog[open]")) wrong.focus();
  }

  document.addEventListener("click", (event) => {
    document.querySelectorAll("details.menu[open]").forEach((menu) => {
      if (!menu.contains(event.target)) menu.open = false;
    });
    const eye = event.target.closest("[data-show-password]");
    if (eye) {
      const input = eye.parentElement.querySelector("input");
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      eye.setAttribute("aria-pressed", String(show));
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const menu = document.querySelector("details.menu[open]");
    if (menu) {
      menu.open = false;
      menu.querySelector("summary").focus();
      return;
    }
    const editing = document.querySelector("form.edit [data-close]");
    if (editing && !document.querySelector("dialog[open]")) editing.click();
  });

  document.addEventListener("submit", (event) => {
    // htmx puts focus back on the same field after the page updates.
    event.target.querySelector("#new-task")?.focus();
    event.target.querySelector(".tick")?.classList.add("busy");
    const button = event.target.querySelector("[data-busy]");
    if (button) {
      button.setAttribute("aria-busy", "true");
      button.textContent = button.dataset.busy;
    }
  });

  document.addEventListener("input", (event) => {
    // A mark on a field goes as soon as the person starts to fix it.
    if (event.target.getAttribute("aria-invalid")) {
      event.target.removeAttribute("aria-invalid");
      const note = document.getElementById(event.target.getAttribute("aria-describedby"));
      if (note?.classList.contains("error")) note.hidden = true;
    }
    const meter = document.querySelector("[data-meter]");
    if (!meter || event.target.id !== meter.dataset.meter) return;
    const value = event.target.value;
    let level = 0;
    if (value) level = 1;
    if (value.length >= 8) level = 2;
    if (value.length >= 10 && new Set(value).size >= 6) level = 3;
    if (value.length >= 14 && new Set(value).size >= 8) level = 4;
    meter.querySelector(".meter").dataset.level = level;
    meter.querySelector("span").textContent = [
      "",
      "Too short. Use at least 8 characters.",
      "Easy to guess. A longer one is safer.",
      "Good password",
      "Strong password",
    ][level];
  });

  // A page brought back by the Back button may be out of date, or logged out.
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) location.reload();
  });

  document.addEventListener("htmx:afterSettle", start);
  // If the connection drops mid-change, say so instead of doing nothing.
  document.addEventListener("htmx:sendError", () => {
    const note = document.getElementById("offline");
    if (note) note.hidden = false;
    document.querySelectorAll(".busy").forEach((el) => el.classList.remove("busy"));
  });
  start();
})();
