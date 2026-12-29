/**
 * Chore Tracker Task List Card - Displays incomplete tasks for a person
 *
 * Configuration:
 *   type: custom:chore-tracker-task-list-card
 *   person: "person.child"           # Required: person entity ID
 *   title: "My Tasks"                # Optional: card title (default: person's name + "'s Tasks")
 *   show_completed: false            # Optional: show completed tasks (default: false)
 *   task_types:                      # Optional: filter by task type(s)
 *     - daily_task
 *     - chore
 *   show_points: true                # Optional: show points badge (default: true)
 *   show_due_date: true              # Optional: show due date badge (default: true)
 *   show_up_for_grabs: true          # Optional: list tasks to claim for the person (default: true)
 *   compact: false                   # Optional: compact mode (default: false)
 */

const TASK_TYPE_ICONS = {
  daily_task: "mdi:calendar-check",
  chore: "mdi:broom",
  reward_goal: "mdi:trophy",
};

const TASK_TYPE_COLORS = {
  daily_task: "#4caf50",
  chore: "#2196f3",
  reward_goal: "#ff9800",
};

const TASK_TYPE_GROUPS = {
  daily_task: "Daily tasks",
  chore: "Chores",
  reward_goal: "Reward goals",
};

// Register card in picker
window.customCards = window.customCards || [];
window.customCards.push({
  type: "chore-tracker-task-list-card",
  name: "Chore Tracker Task List",
  description: "Display a list of tasks for a person from Chore Tracker",
  preview: true,
  documentationURL: "https://github.com/yourusername/chore_tracker",
});

class ChoreTrackerTaskListCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tasks = [];
    this._upForGrabs = [];
    this._loading = false;
    this._error = null;
    this._config = {};
    this._hass = null;
    this._todoEntityId = null;
    this._lastTodoState = null;
  }

  set hass(hass) {
    const oldHass = this._hass;
    this._hass = hass;

    // Initial fetch when hass is first set
    if (!oldHass && this._config.person) {
      this._findTodoEntity();
      this._fetchTasks();
      return;
    }

    // Check for todo entity state changes to trigger refresh
    if (this._todoEntityId && oldHass) {
      const oldState = oldHass.states[this._todoEntityId];
      const newState = hass.states[this._todoEntityId];

      // Refresh if todo entity state changed (items added/removed/modified)
      if (this._hasStateChanged(oldState, newState)) {
        this._fetchTasks();
      }
    }
  }

  get hass() {
    return this._hass;
  }

  _hasStateChanged(oldState, newState) {
    if (!oldState || !newState) return true;

    // Check state value (number of items)
    if (oldState.state !== newState.state) return true;

    // Attributes change along with the tasks that are up for grabs
    if (oldState.last_updated !== newState.last_updated) return true;

    return false;
  }

  setConfig(config) {
    if (!config.person) {
      throw new Error("You must specify a person entity ID");
    }
    this._config = {
      show_completed: false,
      show_points: true,
      show_due_date: true,
      show_up_for_grabs: true,
      compact: false,
      ...config,
    };

    if (this._hass) {
      this._findTodoEntity();
      this._fetchTasks();
    }
  }

  _findTodoEntity() {
    if (!this._hass || !this._config.person) return;

    for (const entityId of Object.keys(this._hass.states)) {
      if (entityId.startsWith("todo.")) {
        const state = this._hass.states[entityId];
        // Check attributes for person_entity_id
        if (state?.attributes?.person_entity_id === this._config.person) {
          this._todoEntityId = entityId;
          return;
        }
        // Also check if entity ID contains person name pattern
        const personName = this._config.person.replace("person.", "").toLowerCase();
        if (
          entityId.toLowerCase().includes(personName) &&
          entityId.includes("tasks_and_chores")
        ) {
          this._todoEntityId = entityId;
          return;
        }
      }
    }
  }

  async _fetchTasks() {
    if (!this._hass || !this._config.person) return;

    this._loading = true;
    this._error = null;
    this._render();

    try {
      const serviceData = {
        person: this._config.person,
        include_completed: this._config.show_completed,
      };

      // Add status filter if not showing completed
      if (!this._config.show_completed) {
        serviceData.status = "needs_action";
      }

      const [tasks, upForGrabs] = await Promise.all([
        this._getTasks("get_all_tasks", serviceData),
        this._config.show_up_for_grabs
          ? this._getTasks("get_up_for_grabs_tasks", {})
          : [],
      ]);

      this._tasks = this._sortTasks(tasks);
      this._upForGrabs = this._sortTasks(upForGrabs);
      this._loading = false;
      this._render();
    } catch (err) {
      console.error("Failed to fetch tasks:", err);
      this._error = err.message || "Failed to load tasks";
      this._loading = false;
      this._render();
    }
  }

  async _getTasks(service, data) {
    const response = await this._hass.callService(
      "chore_tracker",
      service,
      data,
      undefined,
      false,
      true
    );
    const tasks = response?.response?.tasks || [];
    const types = this._config.task_types;
    return types?.length ? tasks.filter((task) => types.includes(task.task_type)) : tasks;
  }

  _sortTasks(tasks) {
    // Sort tasks: incomplete first, then by due date, then by name
    return tasks.sort((a, b) => {
      // Completed tasks go to bottom
      if (a.status === "completed" && b.status !== "completed") return 1;
      if (a.status !== "completed" && b.status === "completed") return -1;

      // Sort by due date (earliest first, null dates last)
      if (a.due && b.due) {
        return new Date(a.due) - new Date(b.due);
      }
      if (a.due && !b.due) return -1;
      if (!a.due && b.due) return 1;

      // Sort by name
      return (a.summary || "").localeCompare(b.summary || "");
    });
  }

  async _handleClaim(task, button) {
    button.disabled = true;
    try {
      await this._hass.callService("chore_tracker", "claim_task", {
        task_uid: task.uid,
        person: this._config.person,
      });
    } catch (err) {
      console.error("Failed to claim task:", err);
      this._showToast("Failed to claim task: " + err.message);
    }
    await this._fetchTasks();
  }

  async _handleComplete(task) {
    if (!task || !this._hass) return;

    try {
      const todoEntityId = this._todoEntityId || this._findTodoEntityForTask(task);

      if (!todoEntityId) {
        throw new Error("Could not find todo entity for person");
      }

      // Call todo.update_item to mark as completed
      await this._hass.callService("todo", "update_item", {
        entity_id: todoEntityId,
        item: task.uid,
        status: "completed",
      });

      // Immediate optimistic update - remove or mark as completed
      if (!this._config.show_completed) {
        this._tasks = this._tasks.filter((t) => t.uid !== task.uid);
      } else {
        const taskIndex = this._tasks.findIndex((t) => t.uid === task.uid);
        if (taskIndex >= 0) {
          this._tasks[taskIndex] = { ...this._tasks[taskIndex], status: "completed" };
        }
      }
      this._render();

      // Full refresh to ensure consistency
      setTimeout(() => this._fetchTasks(), 500);
    } catch (err) {
      console.error("Failed to complete task:", err);
      this._showToast("Failed to complete task: " + err.message);
      // Refresh to restore state
      this._fetchTasks();
    }
  }

  _findTodoEntityForTask(task) {
    return this._findTodoEntityByPerson(task.assigned_to_person);
  }

  _findTodoEntityByPerson(personEntityId) {
    if (!this._hass || !personEntityId) return null;

    for (const entityId of Object.keys(this._hass.states)) {
      if (entityId.startsWith("todo.")) {
        const state = this._hass.states[entityId];
        if (state?.attributes?.person_entity_id === personEntityId) {
          return entityId;
        }
        const personName = personEntityId.replace("person.", "").toLowerCase();
        if (
          entityId.toLowerCase().includes(personName) &&
          entityId.includes("tasks_and_chores")
        ) {
          return entityId;
        }
      }
    }
    return null;
  }

  _showToast(message) {
    const event = new CustomEvent("hass-notification", {
      detail: { message },
      bubbles: true,
      composed: true,
    });
    this.dispatchEvent(event);
  }

  _formatDueDate(dueDate) {
    if (!dueDate) return null;

    const date = new Date(dueDate);
    const today = new Date();
    today.setHours(0, 0, 0, 0);

    const tomorrow = new Date(today);
    tomorrow.setDate(tomorrow.getDate() + 1);

    const dateOnly = new Date(date);
    dateOnly.setHours(0, 0, 0, 0);

    if (dateOnly.getTime() === today.getTime()) {
      return { text: "Today", isOverdue: false };
    } else if (dateOnly.getTime() === tomorrow.getTime()) {
      return { text: "Tomorrow", isOverdue: false };
    } else if (dateOnly < today) {
      return { text: "Overdue", isOverdue: true };
    } else {
      return {
        text: date.toLocaleDateString(undefined, {
          month: "short",
          day: "numeric",
        }),
        isOverdue: false,
      };
    }
  }

  _getPersonName() {
    if (!this._hass || !this._config.person) return "Tasks";

    const personState = this._hass.states[this._config.person];
    if (personState) {
      return personState.attributes?.friendly_name || personState.state || "Tasks";
    }
    return this._config.person.replace("person.", "").replace(/_/g, " ");
  }

  _getCardTitle() {
    if (this._config.title) {
      return this._config.title;
    }
    return `${this._getPersonName()}'s Tasks`;
  }

  _render() {
    const compact = this._config.compact;

    const styles = `
      :host {
        display: block;
      }
      ha-card {
        overflow: hidden;
      }
      .card-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 16px 16px 8px;
      }
      .card-title {
        font-size: 1.2em;
        font-weight: 500;
        color: var(--primary-text-color);
      }
      .task-count {
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 0.85em;
        font-weight: 500;
      }
      .task-list {
        padding: 0 8px 8px;
      }
      .group-title {
        padding: 8px 8px 4px;
        font-size: 0.9em;
        font-weight: 500;
        color: var(--secondary-text-color);
      }
      .claim-btn {
        border: none;
        border-radius: 8px;
        padding: 8px 12px;
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        font: inherit;
        font-weight: 500;
        cursor: pointer;
      }
      .claim-btn:disabled {
        opacity: 0.5;
      }
      .task-item {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: ${compact ? "8px" : "12px"};
        margin-bottom: 4px;
        background: var(--card-background-color, var(--secondary-background-color));
        border-radius: 12px;
        transition: all 0.2s ease;
        cursor: pointer;
      }
      .task-item:hover {
        background: var(--secondary-background-color);
      }
      .task-item.completed {
        opacity: 0.5;
      }
      .task-item.completed .task-name {
        text-decoration: line-through;
      }
      .checkbox {
        width: ${compact ? "24px" : "32px"};
        height: ${compact ? "24px" : "32px"};
        min-width: ${compact ? "24px" : "32px"};
        border-radius: 50%;
        border: 2px solid var(--primary-color);
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        transition: all 0.2s ease;
        background: transparent;
      }
      .checkbox:hover {
        background: var(--primary-color);
      }
      .checkbox:hover ha-icon {
        opacity: 1;
      }
      .checkbox ha-icon {
        --mdc-icon-size: ${compact ? "16px" : "20px"};
        color: var(--text-primary-color, #fff);
        opacity: 0;
        transition: opacity 0.2s ease;
      }
      .task-item.completed .checkbox {
        background: var(--success-color, #4caf50);
        border-color: var(--success-color, #4caf50);
      }
      .task-item.completed .checkbox ha-icon {
        opacity: 1;
      }
      .task-content {
        flex: 1;
        min-width: 0;
      }
      .task-name {
        font-size: ${compact ? "0.95em" : "1em"};
        font-weight: 500;
        color: var(--primary-text-color);
        word-wrap: break-word;
        margin-bottom: ${compact ? "2px" : "4px"};
      }
      .task-meta {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        align-items: center;
      }
      .badge {
        display: inline-flex;
        align-items: center;
        gap: 3px;
        padding: 1px 6px;
        border-radius: 10px;
        font-size: 0.75em;
        font-weight: 500;
      }
      .badge ha-icon {
        --mdc-icon-size: 12px;
      }
      .points-badge {
        background: var(--accent-color, #ffc107);
        color: var(--text-primary-color, #000);
      }
      .type-badge {
        background: var(--secondary-background-color, #e0e0e0);
        color: var(--primary-text-color);
      }
      .due-badge {
        background: var(--secondary-background-color, #e0e0e0);
        color: var(--primary-text-color);
      }
      .due-badge.overdue {
        background: var(--error-color, #f44336);
        color: #fff;
      }
      .type-indicator {
        width: 4px;
        height: ${compact ? "32px" : "40px"};
        border-radius: 2px;
        flex-shrink: 0;
      }
      .empty-state {
        padding: 32px 16px;
        text-align: center;
        color: var(--secondary-text-color);
      }
      .empty-state ha-icon {
        --mdc-icon-size: 48px;
        opacity: 0.5;
        margin-bottom: 8px;
      }
      .empty-state .message {
        font-size: 1.1em;
        margin-bottom: 4px;
      }
      .empty-state .submessage {
        font-size: 0.9em;
        opacity: 0.7;
      }
      .loading {
        display: flex;
        justify-content: center;
        align-items: center;
        padding: 32px;
        color: var(--secondary-text-color);
      }
      .error {
        padding: 16px;
        text-align: center;
        color: var(--error-color, #f44336);
      }
      .spinner {
        width: 24px;
        height: 24px;
        border: 3px solid var(--divider-color, #e0e0e0);
        border-top-color: var(--primary-color);
        border-radius: 50%;
        animation: spin 1s linear infinite;
      }
      @keyframes spin {
        to { transform: rotate(360deg); }
      }
      .refresh-btn {
        background: none;
        border: none;
        cursor: pointer;
        padding: 4px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        color: var(--secondary-text-color);
        transition: all 0.2s ease;
      }
      .refresh-btn:hover {
        background: var(--secondary-background-color);
        color: var(--primary-text-color);
      }
      .refresh-btn ha-icon {
        --mdc-icon-size: 20px;
      }
    `;

    let content;

    if (this._loading && !this._tasks.length && !this._upForGrabs.length) {
      content = `
        <div class="loading">
          <div class="spinner"></div>
        </div>
      `;
    } else if (this._error) {
      content = `<div class="error">${this._escapeHtml(this._error)}</div>`;
    } else if (this._tasks.length === 0) {
      content = `
        <div class="empty-state">
          <ha-icon icon="mdi:check-circle-outline"></ha-icon>
          <div class="message">All done!</div>
          <div class="submessage">No tasks to complete right now</div>
        </div>
      `;
    } else {
      content = Object.entries(TASK_TYPE_GROUPS)
        .map(([type, label]) =>
          this._renderGroup(label, this._tasks.filter((task) => task.task_type === type))
        )
        .join("");
    }

    if (!this._error) {
      content += this._renderGroup("Up for grabs", this._upForGrabs);
    }

    const incompleteCount = this._tasks.filter(
      (t) => t.status !== "completed"
    ).length;

    this.shadowRoot.innerHTML = `
      <style>${styles}</style>
      <ha-card>
        <div class="card-header">
          <span class="card-title">${this._escapeHtml(this._getCardTitle())}</span>
          <div style="display: flex; align-items: center; gap: 8px;">
            ${incompleteCount > 0 ? `<span class="task-count">${incompleteCount}</span>` : ""}
            <button class="refresh-btn" id="refresh-btn" title="Refresh">
              <ha-icon icon="mdi:refresh"></ha-icon>
            </button>
          </div>
        </div>
        ${content}
      </ha-card>
    `;

    // Attach event listeners
    const refreshBtn = this.shadowRoot.getElementById("refresh-btn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => this._fetchTasks());
    }

    // Attach click handlers for task items
    this._tasks.forEach((task) => {
      const checkbox = this.shadowRoot.getElementById(`checkbox-${task.uid}`);
      if (checkbox && task.status !== "completed") {
        checkbox.addEventListener("click", (e) => {
          e.stopPropagation();
          this._handleComplete(task);
        });
      }
    });

    this._upForGrabs.forEach((task) => {
      const button = this.shadowRoot.getElementById(`claim-${task.uid}`);
      button?.addEventListener("click", () => this._handleClaim(task, button));
    });
  }

  _renderGroup(label, tasks) {
    if (!tasks.length) return "";
    return `
      <div class="task-list">
        <div class="group-title">${label}</div>
        ${tasks.map((task) => this._renderTaskItem(task)).join("")}
      </div>
    `;
  }

  _renderTaskItem(task) {
    const isCompleted = task.status === "completed";
    const dueInfo = this._formatDueDate(task.due);
    const typeColor = TASK_TYPE_COLORS[task.task_type] || "var(--primary-color)";

    let metaBadges = "";

    if (task.up_for_grabs) {
      metaBadges += `
        <span class="badge type-badge">
          <ha-icon icon="${TASK_TYPE_ICONS[task.task_type]}"></ha-icon>
          ${TASK_TYPE_GROUPS[task.task_type]}
        </span>
      `;
    }

    if (this._config.show_points && task.points) {
      metaBadges += `
        <span class="badge points-badge">
          <ha-icon icon="mdi:star"></ha-icon>
          ${task.points}
        </span>
      `;
    }

    if (this._config.show_due_date && dueInfo) {
      metaBadges += `
        <span class="badge due-badge ${dueInfo.isOverdue ? "overdue" : ""}">
          <ha-icon icon="mdi:calendar"></ha-icon>
          ${this._escapeHtml(dueInfo.text)}
        </span>
      `;
    }

    return `
      <div class="task-item ${isCompleted ? "completed" : ""}" data-uid="${this._escapeHtml(task.uid)}">
        <div class="type-indicator" style="background: ${typeColor}"></div>
        ${task.up_for_grabs ? "" : `
          <div class="checkbox" id="checkbox-${this._escapeHtml(task.uid)}">
            <ha-icon icon="mdi:check"></ha-icon>
          </div>
        `}
        <div class="task-content">
          <div class="task-name">${this._escapeHtml(task.summary)}</div>
          ${metaBadges ? `<div class="task-meta">${metaBadges}</div>` : ""}
        </div>
        ${task.up_for_grabs ? `
          <button class="claim-btn" id="claim-${this._escapeHtml(task.uid)}">Claim</button>
        ` : ""}
      </div>
    `;
  }

  _escapeHtml(text) {
    if (text === null || text === undefined) return "";
    const div = document.createElement("div");
    div.textContent = String(text);
    return div.innerHTML;
  }

  getCardSize() {
    // Base size + number of tasks
    return 1 + Math.min(this._tasks.length + this._upForGrabs.length, 5);
  }

  static getConfigElement() {
    return document.createElement("chore-tracker-task-list-card-editor");
  }

  static getStubConfig() {
    return {
      person: "",
      show_completed: false,
      show_points: true,
      show_due_date: true,
    };
  }
}

// Config editor
class ChoreTrackerTaskListCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
  }

  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _getPersonEntities() {
    if (!this._hass) return [];

    return Object.keys(this._hass.states)
      .filter((entityId) => entityId.startsWith("person."))
      .map((entityId) => ({
        id: entityId,
        name:
          this._hass.states[entityId]?.attributes?.friendly_name ||
          entityId.replace("person.", ""),
      }));
  }

  _render() {
    const persons = this._getPersonEntities();

    this.shadowRoot.innerHTML = `
      <style>
        .form-row {
          margin-bottom: 16px;
        }
        label {
          display: block;
          margin-bottom: 4px;
          font-weight: 500;
        }
        input, select {
          width: 100%;
          padding: 8px;
          border: 1px solid var(--divider-color, #e0e0e0);
          border-radius: 4px;
          box-sizing: border-box;
          background: var(--card-background-color);
          color: var(--primary-text-color);
        }
        .helper {
          font-size: 0.85em;
          color: var(--secondary-text-color);
          margin-top: 4px;
        }
        .checkbox-row {
          display: flex;
          align-items: center;
          gap: 8px;
        }
        .checkbox-row input {
          width: auto;
        }
        .task-types {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
          margin-top: 8px;
        }
        .task-type-chip {
          display: flex;
          align-items: center;
          gap: 4px;
          padding: 4px 12px;
          border-radius: 16px;
          background: var(--secondary-background-color);
          cursor: pointer;
          transition: all 0.2s ease;
          border: 2px solid transparent;
        }
        .task-type-chip.selected {
          background: var(--primary-color);
          color: var(--text-primary-color);
        }
        .task-type-chip input {
          display: none;
        }
      </style>
      <div class="form-row">
        <label for="person">Person *</label>
        <select id="person">
          <option value="">Select a person...</option>
          ${persons
            .map(
              (p) =>
                `<option value="${p.id}" ${this._config.person === p.id ? "selected" : ""}>${p.name}</option>`
            )
            .join("")}
        </select>
        <div class="helper">Select which person's tasks to display</div>
      </div>
      <div class="form-row">
        <label for="title">Card Title</label>
        <input type="text" id="title" value="${this._config.title || ""}" placeholder="Optional - defaults to person's name" />
      </div>
      <div class="form-row">
        <label>Task Types to Show</label>
        <div class="task-types">
          <label class="task-type-chip ${this._isTaskTypeSelected("daily_task") ? "selected" : ""}">
            <input type="checkbox" value="daily_task" ${this._isTaskTypeSelected("daily_task") ? "checked" : ""} />
            Daily Tasks
          </label>
          <label class="task-type-chip ${this._isTaskTypeSelected("chore") ? "selected" : ""}">
            <input type="checkbox" value="chore" ${this._isTaskTypeSelected("chore") ? "checked" : ""} />
            Chores
          </label>
          <label class="task-type-chip ${this._isTaskTypeSelected("reward_goal") ? "selected" : ""}">
            <input type="checkbox" value="reward_goal" ${this._isTaskTypeSelected("reward_goal") ? "checked" : ""} />
            Goals
          </label>
        </div>
        <div class="helper">Leave all unselected to show all types</div>
      </div>
      <div class="form-row">
        <div class="checkbox-row">
          <input type="checkbox" id="show_completed" ${this._config.show_completed ? "checked" : ""} />
          <label for="show_completed">Show completed tasks</label>
        </div>
      </div>
      <div class="form-row">
        <div class="checkbox-row">
          <input type="checkbox" id="show_points" ${this._config.show_points !== false ? "checked" : ""} />
          <label for="show_points">Show points</label>
        </div>
      </div>
      <div class="form-row">
        <div class="checkbox-row">
          <input type="checkbox" id="show_due_date" ${this._config.show_due_date !== false ? "checked" : ""} />
          <label for="show_due_date">Show due dates</label>
        </div>
      </div>
      <div class="form-row">
        <div class="checkbox-row">
          <input type="checkbox" id="show_up_for_grabs" ${this._config.show_up_for_grabs !== false ? "checked" : ""} />
          <label for="show_up_for_grabs">Show tasks that are up for grabs</label>
        </div>
      </div>
      <div class="form-row">
        <div class="checkbox-row">
          <input type="checkbox" id="compact" ${this._config.compact ? "checked" : ""} />
          <label for="compact">Compact mode</label>
        </div>
      </div>
    `;

    // Attach change listeners
    this.shadowRoot.getElementById("person").addEventListener("change", (e) => {
      this._updateConfig("person", e.target.value);
    });

    this.shadowRoot.getElementById("title").addEventListener("change", (e) => {
      this._updateConfig("title", e.target.value || undefined);
    });

    this.shadowRoot
      .getElementById("show_completed")
      .addEventListener("change", (e) => {
        this._updateConfig("show_completed", e.target.checked);
      });

    this.shadowRoot
      .getElementById("show_points")
      .addEventListener("change", (e) => {
        this._updateConfig("show_points", e.target.checked);
      });

    this.shadowRoot
      .getElementById("show_due_date")
      .addEventListener("change", (e) => {
        this._updateConfig("show_due_date", e.target.checked);
      });

    this.shadowRoot
      .getElementById("show_up_for_grabs")
      .addEventListener("change", (e) => {
        this._updateConfig("show_up_for_grabs", e.target.checked);
      });

    this.shadowRoot.getElementById("compact").addEventListener("change", (e) => {
      this._updateConfig("compact", e.target.checked);
    });

    // Task type checkboxes
    this.shadowRoot.querySelectorAll(".task-type-chip input").forEach((checkbox) => {
      checkbox.addEventListener("change", () => {
        this._updateTaskTypes();
      });
    });
  }

  _isTaskTypeSelected(type) {
    if (!this._config.task_types || this._config.task_types.length === 0) {
      return false;
    }
    return this._config.task_types.includes(type);
  }

  _updateTaskTypes() {
    const checkboxes = this.shadowRoot.querySelectorAll(".task-type-chip input");
    const selectedTypes = [];

    checkboxes.forEach((cb) => {
      if (cb.checked) {
        selectedTypes.push(cb.value);
      }
    });

    this._updateConfig(
      "task_types",
      selectedTypes.length > 0 ? selectedTypes : undefined
    );
  }

  _updateConfig(key, value) {
    const newConfig = { ...this._config };

    if (value === undefined || value === "") {
      delete newConfig[key];
    } else {
      newConfig[key] = value;
    }

    this._config = newConfig;

    const event = new CustomEvent("config-changed", {
      detail: { config: newConfig },
      bubbles: true,
      composed: true,
    });
    this.dispatchEvent(event);

    this._render();
  }
}

// Register custom elements (with guards to prevent duplicate registration)
if (!customElements.get("chore-tracker-task-list-card")) {
  customElements.define("chore-tracker-task-list-card", ChoreTrackerTaskListCard);
}
if (!customElements.get("chore-tracker-task-list-card-editor")) {
  customElements.define(
    "chore-tracker-task-list-card-editor",
    ChoreTrackerTaskListCardEditor
  );
}

console.info(
  "%c CHORE-TRACKER-TASK-LIST-CARD %c v1.0.0 ",
  "color: white; background: #4caf50; font-weight: bold;",
  "color: #4caf50; background: white; font-weight: bold;"
);
