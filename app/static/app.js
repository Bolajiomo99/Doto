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

  let refocus = ""; // the handle to return to once a new order is saved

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
    const toast = document.querySelector(".toast[role=status]");
    if (toast) setTimeout(() => toast.classList.add("gone"), 10000);
    document.querySelectorAll("[data-js]").forEach((el) => (el.hidden = false));
    if (refocus) document.getElementById(refocus)?.focus({ preventScroll: true });
    refocus = "";
    const wrong = document.querySelector("main [aria-invalid=true]");
    if (wrong && !document.querySelector("dialog[open]")) wrong.focus();
  }

  // Putting tasks in order: drag the handle, or lift, move and drop with keys.
  const openRows = (list) => [...list.querySelectorAll(":scope > .task:not(.done)")];
  const say = (words) => {
    const said = document.getElementById("order-said");
    if (said) said.textContent = words;
  };
  let lifted = null; // { row, before }: `before` is the order to go back to

  function lift(row) {
    lifted = { row, before: openRows(row.parentElement) };
    row.classList.add("moving");
  }
  function drop(keep) {
    if (!lifted) return;
    const { row, before } = lifted;
    const list = row.parentElement;
    lifted = null;
    row.classList.remove("moving");
    if (!keep) {
      const anchor = list.querySelector(":scope > .task.done");
      before.forEach((each) => list.insertBefore(each, anchor));
      return;
    }
    const after = openRows(list);
    if (after.every((each, place) => each === before[place])) return;
    const form = document.getElementById("order");
    form.elements.ids.value = after.map((each) => each.id.replace("task-", "")).join(",");
    refocus = row.querySelector(".grip").id;
    form.requestSubmit();
  }

  document.addEventListener("pointerdown", (event) => {
    const grip = event.target.closest(".grip");
    if (!grip || event.button !== 0 || lifted) return;
    event.preventDefault();
    grip.focus({ preventScroll: true });
    lift(grip.closest(".task"));
    lifted.pointer = event.pointerId;
  });
  document.addEventListener("pointermove", (event) => {
    if (!lifted || lifted.pointer !== event.pointerId) return;
    lifted.moved = true;
    const { row } = lifted;
    const list = row.parentElement;
    const next = openRows(list).find((each) => {
      const box = each.getBoundingClientRect();
      return each !== row && event.clientY < box.top + box.height / 2;
    });
    const anchor = next || list.querySelector(":scope > .task.done");
    if (row.nextElementSibling !== anchor) list.insertBefore(row, anchor);
    const edge = 70;
    if (event.clientY < edge) scrollBy(0, -12);
    else if (event.clientY > innerHeight - edge) scrollBy(0, 12);
  });
  document.addEventListener("pointerup", (event) => {
    if (lifted?.pointer === event.pointerId) drop(true);
  });
  document.addEventListener("pointercancel", (event) => {
    if (lifted?.pointer === event.pointerId) drop(false);
  });
  document.addEventListener("keydown", (event) => {
    const grip = event.target.closest?.(".grip");
    if (!grip || lifted?.pointer !== undefined) return;
    const row = grip.closest(".task");
    const place = () => {
      const rows = openRows(row.parentElement);
      return `${rows.indexOf(row) + 1} of ${rows.length}`;
    };
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (lifted) {
        say(`Dropped at ${place()}.`);
        drop(true);
      } else {
        lift(row);
        say(`Moving task ${place()}. Use the up and down arrows, then press Enter.`);
      }
    } else if (lifted && (event.key === "ArrowUp" || event.key === "ArrowDown")) {
      event.preventDefault();
      const rows = openRows(row.parentElement);
      const here = rows.indexOf(row);
      if (event.key === "ArrowUp" && here > 0) rows[here - 1].before(row);
      if (event.key === "ArrowDown" && here < rows.length - 1) rows[here + 1].after(row);
      grip.focus();
      say(`Now ${place()}.`);
    } else if (lifted && event.key === "Escape") {
      drop(false);
      grip.focus();
      say("Back where it was.");
    }
  });
  document.addEventListener("focusout", (event) => {
    // Tabbing away keeps the new place, the same as pressing Enter.
    if (lifted && lifted.pointer === undefined && event.target.matches?.(".grip")) {
      setTimeout(() => {
        if (lifted && !lifted.row.contains(document.activeElement)) drop(true);
      }, 0);
    }
  });

  document.addEventListener("click", (event) => {
    document.querySelectorAll("details.menu[open]").forEach((menu) => {
      if (!menu.contains(event.target)) menu.open = false;
    });
    const copy = event.target.closest("[data-copy]");
    if (copy) {
      const link = document.getElementById(copy.dataset.copy);
      link.select();
      const done = () => (copy.querySelector("span").textContent = "Copied");
      navigator.clipboard?.writeText(link.value).then(done, () => {});
    }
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
