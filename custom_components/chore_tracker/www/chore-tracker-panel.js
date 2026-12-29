/**
 * Chore Tracker panel - The sidebar page where admins manage tasks, rewards,
 * claims and points.
 */

// Value of the person selects for tasks without a person
const UP_FOR_GRABS = "up_for_grabs";
const TYPE_GROUPS = { daily_task: "Daily tasks", chore: "Chores", reward_goal: "Reward goals" };
const TYPES = { daily_task: "Daily task", chore: "Chore", reward_goal: "Reward goal" };
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TABS = { tasks: "Tasks", rewards: "Rewards", claims: "Claims", points: "Points" };

/** Create an element. Text is never parsed as HTML. */
function h(tag, props = {}, ...children) {
  const element = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") element.className = value;
    else if (key.startsWith("aria-") || key === "role") element.setAttribute(key, value);
    else element[key] = value;
  }
  element.append(...children.flat().filter((child) => child !== null && child !== undefined));
  return element;
}

const STYLES = `
  :host {
    display: block;
    min-height: 100%;
    background: var(--primary-background-color);
    color: var(--primary-text-color);
  }
  header {
    position: sticky;
    top: 0;
    z-index: 1;
    background: var(--app-header-background-color, var(--primary-color));
    color: var(--app-header-text-color, #fff);
  }
  .toolbar { display: flex; align-items: center; height: 56px; padding: 0 12px; font-size: 20px; }
  .toolbar h1 { font: inherit; margin: 0 12px; }
  nav { display: flex; overflow-x: auto; padding: 0 12px; }
  nav button {
    background: none;
    border: none;
    border-bottom: 3px solid transparent;
    color: inherit;
    font: inherit;
    padding: 12px 16px;
    cursor: pointer;
    opacity: 0.75;
    white-space: nowrap;
  }
  nav button[aria-selected="true"] { border-color: currentColor; opacity: 1; font-weight: 500; }
  main { max-width: 900px; margin: 0 auto; padding: 16px; }
  .bar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-bottom: 16px; }
  .bar .grow { flex: 1; }
  h2 { font-size: 1.1em; font-weight: 500; margin: 24px 0 8px; }
  h3 { font-size: 0.9em; font-weight: 500; margin: 12px 0 8px; color: var(--secondary-text-color); }
  .list {
    background: var(--card-background-color);
    border: 1px solid var(--divider-color);
    border-radius: 12px;
    overflow: hidden;
  }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 12px 16px; }
  .row + .row { border-top: 1px solid var(--divider-color); }
  .row .text { flex: 1 1 200px; min-width: 0; overflow-wrap: anywhere; }
  .row .name { font-weight: 500; }
  .row.off .name { color: var(--secondary-text-color); }
  .detail { color: var(--secondary-text-color); font-size: 0.9em; margin-top: 2px; }
  .value { font-weight: 500; white-space: nowrap; }
  .actions { display: flex; gap: 4px; }
  .empty { padding: 32px 16px; text-align: center; color: var(--secondary-text-color); }
  .error { color: var(--error-color, #db4437); }
  button.plain, button.primary {
    border: none;
    border-radius: 8px;
    padding: 8px 12px;
    font: inherit;
    font-weight: 500;
    cursor: pointer;
    background: none;
    color: var(--primary-color);
  }
  button.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  button.danger { color: var(--error-color, #db4437); }
  button:disabled { opacity: 0.5; cursor: default; }
  button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: 1px;
  }
  dialog {
    width: min(480px, calc(100vw - 32px));
    box-sizing: border-box;
    border: none;
    border-radius: 16px;
    padding: 24px;
    background: var(--card-background-color);
    color: var(--primary-text-color);
  }
  dialog::backdrop { background: rgba(0, 0, 0, 0.5); }
  dialog h2 { margin: 0 0 16px; font-size: 1.3em; }
  dialog .actions { justify-content: flex-end; margin-top: 24px; }
  label.field { display: block; margin-bottom: 16px; }
  label.field > span, legend { display: block; margin-bottom: 4px; font-size: 0.9em; }
  label.check { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
  fieldset { border: none; margin: 0 0 16px; padding: 0; }
  .days { display: flex; flex-wrap: wrap; gap: 4px 12px; }
  .days label { display: flex; align-items: center; gap: 4px; }
  label.field input, label.field select, label.field textarea, .bar select {
    box-sizing: border-box;
    font: inherit;
    padding: 8px;
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    background: var(--primary-background-color);
    color: var(--primary-text-color);
  }
  label.field input, label.field select, label.field textarea { width: 100%; }
  [hidden] { display: none !important; }
`;

class ChoreTrackerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = "tasks";
    this._person = "";
    this._showCompleted = false;
    this._data = null;
    this._error = null;
    this._fetchId = 0;
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (!old) {
      this._build();
      this._fetch();
    } else if (this._trackedStates(old) !== this._trackedStates(hass)) {
      this._fetch();
    }
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }

  /** Summarize the entities that change whenever tasks, claims or points do. */
  _trackedStates(hass) {
    return Object.values(hass.states)
      .filter((state) => state.attributes.person_entity_id)
      .map((state) => state.entity_id + state.last_updated)
      .join();
  }

  _people() {
    const ids = Object.values(this._hass.states)
      .map((state) => state.attributes.person_entity_id)
      .filter(Boolean);
    return [...new Set(ids)]
      .map((id) => ({ id, name: this._personName(id) }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  _personName(id) {
    return this._hass.states[id]?.attributes.friendly_name || id || "Unknown";
  }

  _call(service, data = {}) {
    return this._hass.callService("chore_tracker", service, data, undefined, false);
  }

  async _get(service, data = {}) {
    const result = await this._hass.callService(
      "chore_tracker", service, data, undefined, false, true
    );
    return result.response;
  }

  async _fetch() {
    const id = ++this._fetchId;
    let data = null;
    let error = null;
    try {
      // The points sensors can lag seconds behind, so ask for the points instead
      const people = this._people().map(({ id }) => id);
      const [{ tasks }, { rewards }, { claims }, ...summaries] = await Promise.all([
        this._get("get_task_definitions"),
        this._get("get_rewards", { available_only: false }),
        this._get("get_reward_claims"),
        ...people.map((person) => this._get("get_person_summary", { person })),
      ]);
      const points = Object.fromEntries(people.map((id, i) => [id, summaries[i].points]));
      data = { tasks, rewards, claims, points };
    } catch (err) {
      error = err.message || "Could not load the chore tracker";
    }
    // A newer request already has fresher data
    if (id !== this._fetchId) return;
    this._data = data || this._data;
    this._error = error;
    this._render();
  }

  _build() {
    this._menu = h("ha-menu-button");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    this._nav = h("nav", { role: "tablist" });
    this._main = h("main");
    this._dialog = h("dialog");
    this.shadowRoot.append(
      h("style", { textContent: STYLES }),
      h("header", {}, h("div", { class: "toolbar" }, this._menu, h("h1", {}, "Chore Tracker")), this._nav),
      this._main,
      this._dialog
    );
    this._render();
  }

  _render() {
    const pending = this._data?.claims.filter((claim) => !claim.approved).length;
    this._nav.replaceChildren(
      ...Object.entries(TABS).map(([tab, label]) =>
        h(
          "button",
          {
            role: "tab",
            "aria-selected": String(tab === this._tab),
            onclick: () => {
              this._tab = tab;
              this._render();
            },
          },
          tab === "claims" && pending ? `${label} (${pending})` : label
        )
      )
    );
    const error = this._error ? h("p", { class: "error", role: "alert" }, this._error) : null;
    let content = [];
    if (this._data) {
      content = {
        tasks: () => this._renderTasks(),
        rewards: () => this._renderRewards(),
        claims: () => this._renderClaims(),
        points: () => this._renderPoints(),
      }[this._tab]();
    } else if (!error) {
      content = [h("div", { class: "empty" }, "Loading…")];
    }
    this._main.replaceChildren(...[error, ...content].filter(Boolean));
  }

  _button(label, onclick, style = "plain", description = label) {
    return h("button", { class: style, type: "button", "aria-label": description, onclick }, label);
  }

  _list(rows, empty) {
    return h("div", { class: "list" }, rows.length ? rows : h("div", { class: "empty" }, empty));
  }

  _row({ name, details, value, actions, off = false }) {
    return h(
      "div",
      { class: off ? "row off" : "row" },
      h(
        "div",
        { class: "text" },
        h("div", { class: "name" }, name),
        ...details.filter(Boolean).map((detail) => h("div", { class: "detail" }, detail))
      ),
      value ? h("div", { class: "value" }, value) : null,
      h("div", { class: "actions" }, actions)
    );
  }

  _formatDate(value) {
    // A date without a time would be read as UTC, and can show as the day before
    const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
    return date.toLocaleDateString(this._hass.locale?.language, {
      weekday: "short", month: "short", day: "numeric",
    });
  }

  _today() {
    const now = new Date();
    return [now.getFullYear(), now.getMonth() + 1, now.getDate()]
      .map((part) => String(part).padStart(2, "0"))
      .join("-");
  }

  // Tasks

  _renderTasks() {
    const people = this._people();
    const ids = [
      ...new Set([
        ...people.map((person) => person.id),
        ...this._data.tasks.map((task) => task.assigned_to_person).filter(Boolean),
      ]),
    ];
    const filter = h(
      "select",
      {
        "aria-label": "Person",
        onchange: (ev) => {
          this._person = ev.target.value;
          this._render();
        },
      },
      h("option", { value: "" }, "Everyone"),
      h("option", { value: UP_FOR_GRABS }, "Up for grabs"),
      ids.map((id) => h("option", { value: id }, this._personName(id)))
    );
    filter.value = this._person;
    const bar = h(
      "div",
      { class: "bar" },
      filter,
      h(
        "label",
        {},
        h("input", {
          type: "checkbox",
          checked: this._showCompleted,
          onchange: (ev) => {
            this._showCompleted = ev.target.checked;
            this._render();
          },
        }),
        " Show completed one-time tasks"
      ),
      h("div", { class: "grow" }),
      this._button("Add task", () => this._editTask(), "primary")
    );
    const sections = [UP_FOR_GRABS, ...ids]
      .filter((id) => !this._person || id === this._person)
      .flatMap((id) => {
        const tasks = this._data.tasks
          .filter((task) => (task.assigned_to_person || UP_FOR_GRABS) === id)
          .filter((task) => task.repeats || this._showCompleted || task.status !== "completed")
          .sort((a, b) => b.repeats - a.repeats || a.name.localeCompare(b.name));
        return [
          h("h2", {}, id === UP_FOR_GRABS ? "Up for grabs" : this._personName(id)),
          ...(tasks.length ? this._renderTaskGroups(tasks) : [this._list([], "No tasks")]),
        ];
      });
    return [bar, ...sections];
  }

  _renderTaskGroups(tasks) {
    return Object.entries(TYPE_GROUPS).flatMap(([type, label]) => {
      const group = tasks.filter((task) => task.task_type === type);
      if (!group.length) return [];
      return [h("h3", {}, label), this._list(group.map((task) => this._renderTask(task)))];
    });
  }

  _renderTask(task) {
    const done = !task.repeats && task.status === "completed";
    return this._row({
      name: task.name,
      off: done,
      value: `${task.points} pts`,
      details: [
        [
          this._describeSchedule(task),
          this._describeStatus(task),
          task.claimed_by ? `Claimed by ${this._personName(task.claimed_by)}` : null,
        ].filter(Boolean).join(" · "),
        task.description,
      ],
      actions: [
        done ? null : this._button("Edit", () => this._editTask(task), "plain", `Edit ${task.name}`),
        this._button("Delete", () => this._deleteTask(task), "plain danger", `Delete ${task.name}`),
      ],
    });
  }

  _describeSchedule(task) {
    if (!task.repeats) return task.due ? `Due ${this._formatDate(task.due)}` : "One time";
    const { frequency, days_of_week, end_date } = task.recurrence;
    let schedule = "Every day";
    if (frequency === "weekly") {
      const start = (task.due || task.created_at).slice(0, 10);
      const day = (new Date(`${start}T00:00:00`).getDay() + 6) % 7;
      schedule = `Weekly on ${DAYS[day]}`;
    } else if (frequency === "specific_days") {
      schedule = [...days_of_week].sort().map((day) => DAYS[day]).join(", ");
    }
    if (!end_date) return schedule;
    const verb = end_date < this._today() ? "ended" : "until";
    return `${schedule}, ${verb} ${this._formatDate(end_date)}`;
  }

  _describeStatus(task) {
    if (!task.repeats) return task.status === "completed" ? "Completed" : null;
    if (!task.last_instance) return "Not started yet";
    if (!task.status) return null;
    const done = task.status === "completed";
    if (task.last_instance === this._today()) return done ? "Done today" : "Open today";
    const day = this._formatDate(task.last_instance);
    return done ? `Last done for ${day}` : `Open since ${day}`;
  }

  _editTask(task = null) {
    const people = this._people().map((person) => [person.id, person.name]);
    const assigned = task?.assigned_to_person;
    if (assigned && !people.some(([id]) => id === assigned)) {
      people.push([assigned, this._personName(assigned)]);
    }
    people.unshift([UP_FOR_GRABS, "N/A (up for grabs)"]);
    const person = task ? assigned || UP_FOR_GRABS : this._person || people[1]?.[0];
    const frequencies = [
      ["daily", "Every day"],
      ["weekly", "Every week"],
      ["specific_days", "On specific days"],
    ];
    // A repeating task is stopped by deleting it
    if (!task?.repeats) frequencies.unshift(["one_time", "Does not repeat"]);

    const recurrence = task?.recurrence;
    const inputs = {
      name: h("input", { required: true, value: task?.name || "" }),
      person: this._select(people, person),
      task_type: this._select(Object.entries(TYPES), task?.task_type || "chore"),
      points: h("input", { type: "number", min: 1, required: true, value: task?.points ?? 10 }),
      description: h("textarea", { rows: 2, value: task?.description || "" }),
      frequency: this._select(frequencies, recurrence?.frequency || frequencies[0][0]),
      due: h("input", { type: "date", value: task?.due || "" }),
      end: h("input", { type: "date", value: recurrence?.end_date || "" }),
    };
    const days = DAYS.map((_, day) =>
      h("input", { type: "checkbox", checked: recurrence?.days_of_week?.includes(day) || false })
    );
    const dueLabel = h("span");
    const dueField = h("label", { class: "field" }, dueLabel, inputs.due);
    const endField = this._field("Last day (optional)", inputs.end);
    const daysField = h(
      "fieldset",
      {},
      h("legend", {}, "Days"),
      h("div", { class: "days" }, days.map((input, day) => h("label", {}, input, DAYS[day])))
    );
    const update = () => {
      const frequency = inputs.frequency.value;
      dueLabel.textContent =
        frequency === "weekly" ? "Repeats on the weekday of (optional)" : "Due date (optional)";
      dueField.hidden = !["one_time", "weekly"].includes(frequency);
      endField.hidden = frequency === "one_time";
      daysField.hidden = frequency !== "specific_days";
    };
    inputs.frequency.onchange = update;
    update();

    this._openForm({
      title: task ? "Edit task" : "Add task",
      fields: [
        this._field("Name", inputs.name),
        this._field("Assigned to", inputs.person),
        this._field("Type", inputs.task_type),
        this._field("Points", inputs.points),
        this._field("Description (optional)", inputs.description),
        this._field("Repeats", inputs.frequency),
        daysField,
        dueField,
        endField,
      ],
      submit: async () => {
        const frequency = inputs.frequency.value;
        const data = {
          name: inputs.name.value.trim(),
          person: inputs.person.value === UP_FOR_GRABS ? null : inputs.person.value,
          task_type: inputs.task_type.value,
          points: Number(inputs.points.value),
          description: inputs.description.value.trim(),
          recurrence_frequency: frequency,
        };
        if (frequency === "specific_days") {
          data.recurrence_days_of_week = days.flatMap((input, day) => (input.checked ? [day] : []));
          if (!data.recurrence_days_of_week.length) throw new Error("Select at least one day");
        }
        if (inputs.end.value && !endField.hidden) data.recurrence_end_date = inputs.end.value;
        const due = dueField.hidden ? null : inputs.due.value || null;
        if (task) {
          await this._call("update_task", { ...data, task_uid: task.uid, due_date: due });
        } else {
          await this._call("assign_chore", due ? { ...data, due_date: due } : data);
        }
      },
    });
  }

  _deleteTask(task) {
    this._openForm({
      title: `Delete ${task.name}?`,
      fields: [
        h(
          "p",
          {},
          task.repeats
            ? "It stops repeating, and an open copy is removed. Completed days and earned points stay."
            : "This can not be undone. Earned points stay."
        ),
      ],
      action: "Delete",
      submit: () => this._call("delete_task", { task_uid: task.uid }),
    });
  }

  // Rewards

  _renderRewards() {
    const rewards = [...this._data.rewards].sort(
      (a, b) => b.available - a.available || a.name.localeCompare(b.name)
    );
    return [
      h(
        "div",
        { class: "bar" },
        h("div", { class: "grow" }),
        this._button("Add reward", () => this._editReward(), "primary")
      ),
      this._list(
        rewards.map((reward) =>
          this._row({
            name: reward.name,
            off: !reward.available,
            value: `${reward.point_cost} pts`,
            details: [
              [
                reward.repeatable ? "Can be claimed repeatedly" : "Can be claimed once",
                reward.available ? null : "Not available",
              ].filter(Boolean).join(" · "),
              reward.description,
            ],
            actions: [
              this._button("Edit", () => this._editReward(reward), "plain", `Edit ${reward.name}`),
              this._button(
                "Delete", () => this._deleteReward(reward), "plain danger", `Delete ${reward.name}`
              ),
            ],
          })
        ),
        "No rewards yet"
      ),
    ];
  }

  _editReward(reward = null) {
    const inputs = {
      name: h("input", { required: true, value: reward?.name || "" }),
      cost: h("input", { type: "number", min: 1, required: true, value: reward?.point_cost ?? 50 }),
      description: h("textarea", { rows: 2, value: reward?.description || "" }),
      repeatable: h("input", { type: "checkbox", checked: reward?.repeatable ?? true }),
      available: h("input", { type: "checkbox", checked: reward?.available ?? true }),
    };
    this._openForm({
      title: reward ? "Edit reward" : "Add reward",
      fields: [
        this._field("Name", inputs.name),
        this._field("Cost in points", inputs.cost),
        this._field("Description (optional)", inputs.description),
        this._check("Can be claimed more than once", inputs.repeatable),
        reward ? this._check("Available to claim", inputs.available) : null,
      ],
      submit: () => {
        const data = {
          name: inputs.name.value.trim(),
          point_cost: Number(inputs.cost.value),
          description: inputs.description.value.trim(),
          repeatable: inputs.repeatable.checked,
        };
        return reward
          ? this._call("update_reward", {
              ...data, reward_uid: reward.uid, available: inputs.available.checked,
            })
          : this._call("create_reward", data);
      },
    });
  }

  _deleteReward(reward) {
    this._openForm({
      title: `Delete ${reward.name}?`,
      fields: [h("p", {}, "It can no longer be claimed. Approved claims stay in the history.")],
      action: "Delete",
      submit: () => this._call("delete_reward", { reward_uid: reward.uid }),
    });
  }

  // Claims

  _renderClaims() {
    const claims = [...this._data.claims].sort((a, b) => b.claimed_at.localeCompare(a.claimed_at));
    const row = (claim) =>
      this._row({
        name: claim.reward_name,
        value: `${claim.point_cost} pts`,
        details: [
          `${this._personName(claim.claimant_person)} · Claimed ${this._formatDate(claim.claimed_at)}`,
          claim.approved
            ? `Approved ${this._formatDate(claim.approved_at)}` +
              (claim.approved_by_person ? ` by ${this._personName(claim.approved_by_person)}` : "")
            : null,
        ],
        actions: claim.approved
          ? []
          : [
              this._button("Approve", (ev) => this._settleClaim(ev, "approve_reward", claim)),
              this._button("Deny", (ev) => this._settleClaim(ev, "deny_reward", claim), "plain danger"),
            ],
      });
    return [
      h("h2", {}, "Waiting for approval"),
      this._list(claims.filter((claim) => !claim.approved).map(row), "Nothing to approve"),
      h("h2", {}, "History"),
      this._list(claims.filter((claim) => claim.approved).map(row), "No approved claims yet"),
    ];
  }

  async _settleClaim(ev, service, claim) {
    ev.currentTarget.disabled = true;
    let error = null;
    try {
      await this._call(service, { claim_uid: claim.uid });
    } catch (err) {
      error = err.message;
    }
    await this._fetch();
    if (error) {
      this._error = error;
      this._render();
    }
  }

  // Points

  _renderPoints() {
    return [
      this._list(
        this._people().map((person) => {
          const points = this._data.points[person.id];
          return this._row({
            name: person.name,
            value: `${points?.points_available ?? 0} pts available`,
            details: [
              `${points?.total_points ?? 0} earned · ${points?.points_spent ?? 0} spent · ${points?.points_pending_approval ?? 0} waiting for approval`,
            ],
            actions: [
              this._button(
                "Adjust", () => this._adjustPoints(person), "plain", `Adjust points of ${person.name}`
              ),
            ],
          });
        }),
        "No tracked people. Choose them in the settings of the integration."
      ),
    ];
  }

  _adjustPoints(person) {
    const amount = h("input", { type: "number", required: true, step: 1 });
    this._openForm({
      title: `Adjust points of ${person.name}`,
      fields: [this._field("Points to add, or a negative number to take away", amount)],
      submit: () =>
        this._call("adjust_points", { person: person.id, amount: Number(amount.value) }),
    });
  }

  // Forms

  _field(label, input) {
    return h("label", { class: "field" }, h("span", {}, label), input);
  }

  _check(label, input) {
    return h("label", { class: "check" }, input, label);
  }

  _select(options, value) {
    const select = h("select", {}, options.map(([id, label]) => h("option", { value: id }, label)));
    if (value) select.value = value;
    return select;
  }

  _openForm({ title, fields, submit, action = "Save" }) {
    const error = h("p", { class: "error", role: "alert", hidden: true });
    const button = h(
      "button",
      { class: action === "Delete" ? "plain danger" : "primary", type: "submit" },
      action
    );
    const form = h(
      "form",
      {
        onsubmit: async (ev) => {
          ev.preventDefault();
          button.disabled = true;
          error.hidden = true;
          try {
            await submit();
          } catch (err) {
            error.textContent = err.message || "Something went wrong";
            error.hidden = false;
            button.disabled = false;
            return;
          }
          this._dialog.close();
          this._fetch();
        },
      },
      h("h2", {}, title),
      fields,
      error,
      h(
        "div",
        { class: "actions" },
        this._button("Cancel", () => this._dialog.close()),
        button
      )
    );
    this._dialog.replaceChildren(form);
    this._dialog.showModal();
  }
}

if (!customElements.get("chore-tracker-panel")) {
  customElements.define("chore-tracker-panel", ChoreTrackerPanel);
}
