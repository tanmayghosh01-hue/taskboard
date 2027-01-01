// Browser-only stand-in for the Flask API, used on static hosts such as GitHub Pages.
// Tasks live in this browser's localStorage.
const STORAGE_KEY = "taskboard.tasks";

function localApi(method, path = "", body = {}) {
  let tasks = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
  const save = () => localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks));

  if (method === "GET") return tasks;

  const id = Number(path.slice(1));
  const current = tasks.find((task) => task.id === id);
  if (method !== "POST" && !current) throw new Error("Task not found.");

  if (method === "DELETE") {
    tasks = tasks.filter((task) => task !== current);
    save();
    return null;
  }

  const { position, ...fields } = body;
  if ("title" in fields) {
    fields.title = fields.title.trim();
    if (!fields.title) throw new Error("Title is required.");
  }
  if ("notes" in fields) fields.notes = fields.notes.trim();
  if ("due" in fields) fields.due = fields.due || null;

  const task = {
    ...(current ?? { id: Math.max(0, ...tasks.map((t) => t.id)) + 1 }),
    ...fields,
  };
  if (current && position === undefined && task.status === current.status) {
    tasks[tasks.indexOf(current)] = task; // plain edit: keep its place
  } else {
    // Array order is display order, so insert before the task now at `position`.
    tasks = tasks.filter((t) => t !== current);
    const next = tasks.filter((t) => t.status === task.status)[position];
    tasks.splice(next ? tasks.indexOf(next) : tasks.length, 0, task);
  }
  save();
  return task;
}
