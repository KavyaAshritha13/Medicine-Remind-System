// --- Segmented control (Before Food / Any Time / After Food) --------------
document.querySelectorAll(".segmented").forEach(function (group) {
  const hiddenInput = group.parentElement.querySelector('input[type="hidden"][name="food_instruction"]');
  group.querySelectorAll(".segmented-option").forEach(function (btn) {
    btn.addEventListener("click", function () {
      group.querySelectorAll(".segmented-option").forEach(function (b) { b.classList.remove("active"); });
      btn.classList.add("active");
      if (hiddenInput) hiddenInput.value = btn.dataset.value;
    });
  });
});

// --- Add-time buttons -------------------------------------------------------
function addTimeRow(listEl) {
  const row = document.createElement("div");
  row.className = "reminder-time-row";
  row.innerHTML =
    '<input type="time" name="reminder_times[]" class="form-control-soft" value="08:00" required>' +
    '<button type="button" class="remove-time-btn" aria-label="Remove time">&times;</button>';
  listEl.appendChild(row);
  row.querySelector(".remove-time-btn").addEventListener("click", function () {
    row.remove();
  });
}

document.querySelectorAll("[data-add-time]").forEach(function (btn) {
  btn.addEventListener("click", function () {
    const modal = btn.closest(".modal-content");
    const list = modal.querySelector("[data-times-list]");
    addTimeRow(list);
  });
});

// --- Populate Edit modal from the clicked "Edit" button's data-* attrs -----
const editModalEl = document.getElementById("editMedicineModal");
if (editModalEl) {
  editModalEl.addEventListener("show.bs.modal", function (event) {
    const btn = event.relatedTarget;
    if (!btn) return;

    const id = btn.dataset.id;
    const name = btn.dataset.name || "";
    const strength = btn.dataset.strength || "";
    const food = btn.dataset.food || "any";
    const notes = btn.dataset.notes || "";
    const times = (btn.dataset.times || "").split(",").filter(Boolean);

    document.getElementById("editMedicineForm").action = "/medicines/" + id + "/edit";
    document.getElementById("edit-name").value = name;
    document.getElementById("edit-strength").value = strength;
    document.getElementById("edit-notes").value = notes;
    document.getElementById("edit-food-input").value = food;

    const segmented = document.getElementById("edit-food-segmented");
    segmented.querySelectorAll(".segmented-option").forEach(function (b) {
      b.classList.toggle("active", b.dataset.value === food);
    });

    const timesList = document.getElementById("edit-times-list");
    timesList.innerHTML = "";
    (times.length ? times : ["08:00"]).forEach(function (t) {
      const row = document.createElement("div");
      row.className = "reminder-time-row";
      row.innerHTML =
        '<input type="time" name="reminder_times[]" class="form-control-soft" value="' + t + '" required>' +
        '<button type="button" class="remove-time-btn" aria-label="Remove time">&times;</button>';
      timesList.appendChild(row);
      row.querySelector(".remove-time-btn").addEventListener("click", function () {
        row.remove();
      });
    });
  });
}
