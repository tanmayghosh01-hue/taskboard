const $ = (selector, root = document) => root.querySelector(selector);

const dialog = $("#dialog");
const form = $("#form");
const columns = [...document.querySelectorAll(".column")];

let tasks = [];        // the last list we loaded
let editingId = null;  // null while creating a new task
let dragged = null;    // the card element being dragged

// ---------- Data ----------

async function api(method, path = "", body) {
  if (!USE_SERVER) return localApi(method, path, body);

  let response;
  try {
    response = await fetch(`/api/tasks${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the server. Check that app.py is running.");
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error ?? `Request failed (${response.status}).`);
  return data;
}

async function refresh() {
  tasks = await api("GET");
  render();
}

function showError(element, error) {
  element.textContent = error?.message ?? "";
  element.hidden = !error;
}

// ---------- Rendering ----------

function localToday() {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

const isOverdue = (task) => Boolean(task.due) && task.status !== "done" && task.due < localToday();

function makeCard(task) {
  const card = $("#card").content.cloneNode(true).firstElementChild;
  card.dataset.id = task.id;
  // textContent (not innerHTML) keeps user text from running as HTML.
  $(".open", card).textContent = task.title;
  $(".notes", card).textContent = task.notes;

  const priority = $(".priority", card);
  priority.textContent = `${task.priority[0].toUpperCase()}${task.priority.slice(1)} priority`;
  priority.dataset.level = task.priority;

  if (task.due) {
    const due = $(".due", card);
    const label = new Date(`${task.due}T00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
    due.dateTime = task.due;
    due.textContent = isOverdue(task) ? `Overdue, ${label}` : `Due ${label}`;
    due.classList.toggle("overdue", isOverdue(task));
  }
  return card;
}

function render() {
  const query = $("#search").value.trim().toLowerCase();
  const level = $("#filter").value;
  const visible = tasks.filter((task) =>
    (!level || task.priority === level) &&
    `${task.title} ${task.notes}`.toLowerCase().includes(query));

  for (const column of columns) {
    const cards = visible.filter((task) => task.status === column.dataset.status);
    $(".list", column).replaceChildren(...cards.map(makeCard));
    $(".count", column).textContent = cards.length;
  }

  const open = tasks.filter((task) => task.status !== "done").length;
  const overdue = tasks.filter(isOverdue).length;
  $("#summary").textContent = `${open} open${overdue ? `, ${overdue} overdue` : ""}`;
}

// ---------- Create, edit, delete ----------

function openDialog(task) {
  editingId = task?.id ?? null;
  form.reset();
  const values = task ?? { title: "", notes: "", status: "todo", priority: "medium", due: "" };
  for (const name of ["title", "notes", "status", "priority", "due"]) {
    form.elements[name].value = values[name] ?? "";
  }
  $("#dialog-title").textContent = task ? "Edit task" : "New task";
  $("#delete").hidden = !task;
  showError($("#form-error"));
  dialog.showModal();
}

// Run a change from the dialog; keep it open with a message if the change fails.
async function submitChange(change) {
  const buttons = form.querySelectorAll("button");
  buttons.forEach((button) => { button.disabled = true; });
  try {
    await change();
    await refresh();
    showError($("#error"));
    dialog.close();
  } catch (error) {
    showError($("#form-error"), error);
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form));
  submitChange(() => editingId === null ? api("POST", "", data) : api("PATCH", `/${editingId}`, data));
});

$("#delete").addEventListener("click", () => {
  if (confirm("Delete this task? This can't be undone.")) {
    submitChange(() => api("DELETE", `/${editingId}`));
  }
});

$("#cancel").addEventListener("click", () => dialog.close());
$("#new").addEventListener("click", () => openDialog());
$("#search").addEventListener("input", render);
$("#filter").addEventListener("change", render);

$(".board").addEventListener("click", (event) => {
  const card = event.target.closest(".card");
  if (card) openDialog(tasks.find((task) => task.id === Number(card.dataset.id)));
});

// ---------- Drag and drop ----------

// The card the dragged one should land before, or undefined for the end of the list.
function cardBelow(list, y) {
  return [...list.querySelectorAll(".card:not(.dragging)")].find((card) => {
    const box = card.getBoundingClientRect();
    return y < box.top + box.height / 2;
  });
}

// Index in the full column, so dropping works even while a filter hides some cards.
function dropIndex(status, draggedId, nextCard) {
  const ids = tasks.filter((t) => t.status === status && t.id !== draggedId).map((t) => t.id);
  return nextCard ? ids.indexOf(Number(nextCard.dataset.id)) : ids.length;
}

document.addEventListener("dragstart", (event) => {
  dragged = event.target.closest?.(".card") ?? null;
  if (!dragged) return;
  event.dataTransfer.effectAllowed = "move";
  event.dataTransfer.setData("text/plain", dragged.dataset.id);
  dragged.classList.add("dragging");
});

document.addEventListener("dragend", () => {
  dragged?.classList.remove("dragging");
  dragged = null;
  columns.forEach((column) => column.classList.remove("over"));
});

for (const column of columns) {
  column.addEventListener("dragover", (event) => {
    if (!dragged) return;
    event.preventDefault(); // allows the drop
    columns.forEach((other) => other.classList.toggle("over", other === column));
  });

  column.addEventListener("drop", async (event) => {
    if (!dragged) return;
    event.preventDefault();
    const id = Number(dragged.dataset.id);
    const status = column.dataset.status;
    const position = dropIndex(status, id, cardBelow($(".list", column), event.clientY));
    try {
      await api("PATCH", `/${id}`, { status, position });
      await refresh();
      showError($("#error"));
    } catch (error) {
      showError($("#error"), error);
    }
  });
}

refresh().catch((error) => showError($("#error"), error));
