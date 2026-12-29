/**
 * Chore Tracker Card - Custom Lovelace card for displaying tasks/chores
 *
 * Configuration:
 *   type: custom:chore-tracker-card
 *   task_uid: "abc123"           # Required: task UID
 *   icon: "mdi:broom"            # Optional: override icon
 *   image: "/local/room.png"     # Optional: custom image (overrides icon)
 *   name: "Clean Room"           # Optional: override display name
 *   person: "person.child"       # Optional: person for claim action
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

// Register card in picker
window.customCards = window.customCards || [];
window.customCards.push({
  type: "chore-tracker-card",
  name: "Chore Tracker Card",
  description: "Display and manage a task or chore from Chore Tracker",
  preview: true,
  documentationURL: "https://github.com/yourusername/chore_tracker",
});

class ChoreTrackerCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._task = null;
    this._loading = false;
    this._error = null;
    this._config = {};
    this._hass = null;
  }

  set hass(hass) {
    const oldHass = this._hass;
    this._hass = hass;

    // Fetch task data when hass is first set
    if (!oldHass && this._config.task_uid) {
      this._fetchTask();
    }
  }

  get hass() {
    return this._hass;
  }

  setConfig(config) {
    if (!config.task_uid) {
      throw new Error("You must specify task_uid");
    }
    this._config = config;

    if (this._hass) {
      this._fetchTask();
    }
  }

  async _fetchTask() {
    if (!this._hass || !this._config.task_uid) return;

    this._loading = true;
    this._error = null;
    this._render();

    try {
      const response = await this._hass.callService(
        "chore_tracker",
        "get_task",
        { task_uid: this._config.task_uid },
        undefined,
        false,
        true
      );

      this._task = response?.response || null;
      this._loading = false;
      this._render();
    } catch (err) {
      console.error("Failed to fetch task:", err);
      this._error = err.message || "Failed to load task";
      this._loading = false;
      this._render();
    }
  }

  async _handleComplete() {
    if (!this._task || !this._hass) return;

    try {
      // Find the todo entity for this person
      const todoEntityId = this._findTodoEntity(this._task.assigned_to_person);

      if (!todoEntityId) {
        throw new Error("Could not find todo entity for person");
      }

      // Call todo.update_item to mark as completed
      await this._hass.callService("todo", "update_item", {
        entity_id: todoEntityId,
        item: this._task.uid,
        status: "completed",
      });

      // Refresh task data
      await this._fetchTask();
    } catch (err) {
      console.error("Failed to complete task:", err);
      this._showToast("Failed to complete task: " + err.message);
    }
  }

  async _handleClaim() {
    if (!this._task || !this._hass) return;

    // Determine the person claiming (from config or prompt)
    let personEntityId = this._config.person;

    if (!personEntityId) {
      // Try to get from user context or show error
      this._showToast("Please configure 'person' in the card to claim tasks");
      return;
    }

    try {
      await this._hass.callService("chore_tracker", "claim_task", {
        task_uid: this._task.uid,
        person: personEntityId,
      });

      // Refresh task data
      await this._fetchTask();
      this._showToast("Task claimed successfully!");
    } catch (err) {
      console.error("Failed to claim task:", err);
      this._showToast("Failed to claim task: " + err.message);
    }
  }

  _findTodoEntity(personEntityId) {
    if (!this._hass || !personEntityId) return null;

    // Search for todo entities that belong to this person
    for (const entityId of Object.keys(this._hass.states)) {
      if (entityId.startsWith("todo.")) {
        const state = this._hass.states[entityId];
        // Check attributes for person_entity_id
        if (state?.attributes?.person_entity_id === personEntityId) {
          return entityId;
        }
        // Also check if entity ID contains person name pattern
        const personName = personEntityId.replace("person.", "").toLowerCase();
        if (entityId.toLowerCase().includes(personName) &&
            entityId.includes("tasks_and_chores")) {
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
      return "Today";
    } else if (dateOnly.getTime() === tomorrow.getTime()) {
      return "Tomorrow";
    } else if (dateOnly < today) {
      return "Overdue";
    } else {
      return date.toLocaleDateString(undefined, {
        month: "short",
        day: "numeric"
      });
    }
  }

  _getTaskTypeLabel(taskType) {
    const labels = {
      daily_task: "Daily",
      chore: "Chore",
      reward_goal: "Goal",
    };
    return labels[taskType] || taskType;
  }

  _render() {
    const styles = `
      :host {
        display: block;
      }
      ha-card {
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 12px;
        transition: opacity 0.2s ease;
      }
      ha-card.completed {
        opacity: 0.6;
      }
      .header {
        display: flex;
        align-items: flex-start;
        gap: 12px;
      }
      .icon-container {
        width: 48px;
        height: 48px;
        min-width: 48px;
        border-radius: 12px;
        background: var(--primary-color);
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
      }
      .icon-container ha-icon {
        color: var(--text-primary-color, #fff);
        --mdc-icon-size: 28px;
      }
      .icon-container img {
        width: 100%;
        height: 100%;
        object-fit: cover;
      }
      .task-info {
        flex: 1;
        min-width: 0;
      }
      .task-name {
        font-size: 1.1em;
        font-weight: 500;
        color: var(--primary-text-color);
        margin-bottom: 4px;
        word-wrap: break-word;
      }
      .completed .task-name {
        text-decoration: line-through;
        color: var(--secondary-text-color);
      }
      .task-meta {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
      }
      .badge {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 0.85em;
        font-weight: 500;
      }
      .badge ha-icon {
        --mdc-icon-size: 14px;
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
      .up-for-grabs-badge {
        background: var(--warning-color, #ff9800);
        color: #fff;
      }
      .actions {
        display: flex;
        gap: 8px;
        justify-content: flex-end;
        margin-top: 4px;
      }
      .action-btn {
        border: none;
        border-radius: 8px;
        padding: 8px 16px;
        font-size: 0.9em;
        font-weight: 500;
        cursor: pointer;
        display: flex;
        align-items: center;
        gap: 6px;
        transition: all 0.2s ease;
      }
      .action-btn:hover {
        filter: brightness(1.1);
      }
      .action-btn:active {
        transform: scale(0.98);
      }
      .action-btn ha-icon {
        --mdc-icon-size: 18px;
      }
      .complete-btn {
        background: var(--success-color, #4caf50);
        color: #fff;
      }
      .claim-btn {
        background: var(--warning-color, #ff9800);
        color: #fff;
      }
      .completed-status {
        display: flex;
        align-items: center;
        gap: 6px;
        color: var(--success-color, #4caf50);
        font-weight: 500;
      }
      .completed-status ha-icon {
        --mdc-icon-size: 20px;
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
    `;

    let content;

    if (this._loading) {
      content = `
        <div class="loading">
          <div class="spinner"></div>
        </div>
      `;
    } else if (this._error) {
      content = `<div class="error">${this._escapeHtml(this._error)}</div>`;
    } else if (!this._task) {
      content = `<div class="error">No task data available</div>`;
    } else {
      const isCompleted = this._task.status === "completed";
      const showClaimButton = this._task.up_for_grabs && !isCompleted;
      const dueDate = this._formatDueDate(this._task.due);
      const isOverdue = dueDate === "Overdue";
      const taskName = this._config.name || this._task.summary;
      const taskType = this._task.task_type;
      const typeIcon = this._config.icon || TASK_TYPE_ICONS[taskType] || "mdi:checkbox-marked-circle";

      let iconHtml;
      if (this._config.image) {
        iconHtml = `<img src="${this._escapeHtml(this._config.image)}" alt="" />`;
      } else {
        iconHtml = `<ha-icon icon="${this._escapeHtml(typeIcon)}"></ha-icon>`;
      }

      let actionsHtml;
      if (isCompleted) {
        actionsHtml = `
          <div class="completed-status">
            <ha-icon icon="mdi:check-circle"></ha-icon>
            Completed
          </div>
        `;
      } else {
        actionsHtml = `
          ${showClaimButton ? `
            <button class="action-btn claim-btn" id="claim-btn">
              <ha-icon icon="mdi:hand-back-right"></ha-icon>
              Claim
            </button>
          ` : `
            <button class="action-btn complete-btn" id="complete-btn">
              <ha-icon icon="mdi:check"></ha-icon>
              Complete
            </button>
          `}
        `;
      }

      content = `
        <div class="header">
          <div class="icon-container" style="background: ${TASK_TYPE_COLORS[taskType] || "var(--primary-color)"}">
            ${iconHtml}
          </div>
          <div class="task-info">
            <div class="task-name">${this._escapeHtml(taskName)}</div>
            <div class="task-meta">
              <span class="badge points-badge">
                <ha-icon icon="mdi:star"></ha-icon>
                ${this._task.points}
              </span>
              <span class="badge type-badge">
                <ha-icon icon="${this._escapeHtml(TASK_TYPE_ICONS[taskType] || "mdi:checkbox-blank-circle")}"></ha-icon>
                ${this._escapeHtml(this._getTaskTypeLabel(taskType))}
              </span>
              ${dueDate ? `
                <span class="badge due-badge ${isOverdue ? "overdue" : ""}">
                  <ha-icon icon="mdi:calendar"></ha-icon>
                  ${this._escapeHtml(dueDate)}
                </span>
              ` : ""}
              ${this._task.up_for_grabs && !isCompleted ? `
                <span class="badge up-for-grabs-badge">
                  <ha-icon icon="mdi:hand-wave"></ha-icon>
                  Up for grabs
                </span>
              ` : ""}
            </div>
          </div>
        </div>
        <div class="actions">
          ${actionsHtml}
        </div>
      `;
    }

    this.shadowRoot.innerHTML = `
      <style>${styles}</style>
      <ha-card class="${this._task?.status === "completed" ? "completed" : ""}">
        ${content}
      </ha-card>
    `;

    // Attach event listeners after rendering
    const completeBtn = this.shadowRoot.getElementById("complete-btn");
    if (completeBtn) {
      completeBtn.addEventListener("click", () => this._handleComplete());
    }

    const claimBtn = this.shadowRoot.getElementById("claim-btn");
    if (claimBtn) {
      claimBtn.addEventListener("click", () => this._handleClaim());
    }
  }

  _escapeHtml(text) {
    if (text === null || text === undefined) return "";
    const div = document.createElement("div");
    div.textContent = String(text);
    return div.innerHTML;
  }

  getCardSize() {
    return 2;
  }

  static getConfigElement() {
    return document.createElement("chore-tracker-card-editor");
  }

  static getStubConfig() {
    return {
      task_uid: "",
    };
  }
}

// Simple config editor
class ChoreTrackerCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
  }

  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
  }

  _render() {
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
        }
        .helper {
          font-size: 0.85em;
          color: var(--secondary-text-color);
          margin-top: 4px;
        }
      </style>
      <div class="form-row">
        <label for="task_uid">Task UID *</label>
        <input type="text" id="task_uid" value="${this._config.task_uid || ""}" />
        <div class="helper">The unique identifier of the task to display</div>
      </div>
      <div class="form-row">
        <label for="person">Person (for claiming)</label>
        <input type="text" id="person" value="${this._config.person || ""}" placeholder="person.child" />
        <div class="helper">Person entity ID to use when claiming tasks</div>
      </div>
      <div class="form-row">
        <label for="name">Display Name Override</label>
        <input type="text" id="name" value="${this._config.name || ""}" placeholder="Optional" />
      </div>
      <div class="form-row">
        <label for="icon">Icon Override</label>
        <input type="text" id="icon" value="${this._config.icon || ""}" placeholder="mdi:broom" />
      </div>
      <div class="form-row">
        <label for="image">Image URL Override</label>
        <input type="text" id="image" value="${this._config.image || ""}" placeholder="/local/images/task.png" />
        <div class="helper">Overrides the icon if specified</div>
      </div>
    `;

    // Attach change listeners
    const inputs = this.shadowRoot.querySelectorAll("input");
    inputs.forEach((input) => {
      input.addEventListener("change", (e) => this._valueChanged(e));
    });
  }

  _valueChanged(ev) {
    const target = ev.target;
    const newConfig = { ...this._config };

    if (target.value === "") {
      delete newConfig[target.id];
    } else {
      newConfig[target.id] = target.value;
    }

    const event = new CustomEvent("config-changed", {
      detail: { config: newConfig },
      bubbles: true,
      composed: true,
    });
    this.dispatchEvent(event);
  }
}

// Register custom elements (with guards to prevent duplicate registration)
if (!customElements.get("chore-tracker-card")) {
  customElements.define("chore-tracker-card", ChoreTrackerCard);
}
if (!customElements.get("chore-tracker-card-editor")) {
  customElements.define("chore-tracker-card-editor", ChoreTrackerCardEditor);
}

console.info(
  "%c CHORE-TRACKER-CARD %c v1.0.0 ",
  "color: white; background: #2196f3; font-weight: bold;",
  "color: #2196f3; background: white; font-weight: bold;"
);
