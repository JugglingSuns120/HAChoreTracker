/**
 * Chore Tracker Assign Card
 * A Lovelace card for assigning chores to family members
 */

// Register card in picker
window.customCards = window.customCards || [];
window.customCards.push({
  type: "chore-tracker-assign-card",
  name: "Chore Tracker Assign",
  description: "Form to assign chores and tasks to family members",
  preview: true,
  documentationURL: "https://github.com/yourusername/chore_tracker",
});

const TASK_TYPES = {
  chore: "Chore",
  daily_task: "Daily Task",
  reward_goal: "Reward Goal",
};

class ChoreTrackerAssignCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._persons = [];
    this._submitting = false;
  }

  set hass(hass) {
    const oldHass = this._hass;
    this._hass = hass;

    // Refresh person list on first hass set or if states changed
    if (!oldHass) {
      this._refreshPersons();
      this._render();
    }
  }

  get hass() {
    return this._hass;
  }

  setConfig(config) {
    this._config = {
      title: "Assign Chore",
      default_points: 10,
      show_assigned_by: true,
      show_recurrence: true,
      ...config,
    };

    if (this._hass) {
      this._refreshPersons();
      this._render();
    }
  }

  getCardSize() {
    return 4;
  }

  static getConfigElement() {
    return document.createElement("chore-tracker-assign-card-editor");
  }

  static getStubConfig() {
    return {
      title: "Assign Chore",
      default_points: 10,
      show_assigned_by: true,
      show_recurrence: true,
    };
  }

  _refreshPersons() {
    if (!this._hass) return;

    // Find tracked persons via todo entities
    const trackedPersons = [];
    for (const entityId of Object.keys(this._hass.states)) {
      if (entityId.startsWith("todo.") && entityId.includes("tasks_and_chores")) {
        const state = this._hass.states[entityId];
        const personId = state?.attributes?.person_entity_id;
        if (personId && this._hass.states[personId]) {
          const personState = this._hass.states[personId];
          trackedPersons.push({
            id: personId,
            name: personState?.attributes?.friendly_name ||
              personId.replace("person.", "").replace(/_/g, " "),
          });
        }
      }
    }

    // Fall back to all person entities if none tracked
    if (trackedPersons.length === 0) {
      for (const entityId of Object.keys(this._hass.states)) {
        if (entityId.startsWith("person.")) {
          const state = this._hass.states[entityId];
          trackedPersons.push({
            id: entityId,
            name: state?.attributes?.friendly_name ||
              entityId.replace("person.", "").replace(/_/g, " "),
          });
        }
      }
    }

    this._persons = trackedPersons;
  }

  _getStyles() {
    return `
      :host {
        display: block;
      }
      ha-card {
        overflow: hidden;
      }
      .card-header {
        padding: 16px 16px 8px;
        display: flex;
        align-items: center;
        gap: 8px;
      }
      .card-title {
        font-size: 1.2em;
        font-weight: 500;
        color: var(--primary-text-color);
      }
      .form-container {
        padding: 0 16px 16px;
      }
      .form-section {
        margin-bottom: 16px;
        padding-bottom: 16px;
        border-bottom: 1px solid var(--divider-color, #e0e0e0);
      }
      .form-section:last-of-type {
        border-bottom: none;
        margin-bottom: 0;
        padding-bottom: 0;
      }
      .form-row {
        margin-bottom: 12px;
      }
      .form-row:last-child {
        margin-bottom: 0;
      }
      .form-row label {
        display: block;
        margin-bottom: 4px;
        font-weight: 500;
        font-size: 0.9em;
        color: var(--primary-text-color);
      }
      .form-row input,
      .form-row select {
        width: 100%;
        padding: 10px 12px;
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 8px;
        box-sizing: border-box;
        background: var(--card-background-color);
        color: var(--primary-text-color);
        font-size: 1em;
        font-family: inherit;
      }
      .form-row input:focus,
      .form-row select:focus {
        outline: none;
        border-color: var(--primary-color);
        box-shadow: 0 0 0 2px rgba(var(--rgb-primary-color, 3, 169, 244), 0.2);
      }
      .form-row.error input,
      .form-row.error select {
        border-color: var(--error-color, #f44336);
      }
      .error-message {
        color: var(--error-color, #f44336);
        font-size: 0.85em;
        margin-top: 4px;
      }
      .checkbox-row {
        display: flex;
        align-items: center;
        gap: 8px;
      }
      .checkbox-row input[type="checkbox"] {
        width: auto;
        margin: 0;
        cursor: pointer;
      }
      .checkbox-row label {
        margin-bottom: 0;
        cursor: pointer;
      }
      .days-picker-label {
        display: block;
        margin-bottom: 8px;
        font-weight: 500;
        font-size: 0.9em;
        color: var(--primary-text-color);
      }
      .day-chips {
        display: flex;
        gap: 6px;
        flex-wrap: wrap;
      }
      .day-chip {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-width: 40px;
        padding: 8px 12px;
        border-radius: 20px;
        background: var(--secondary-background-color, #f5f5f5);
        cursor: pointer;
        transition: all 0.2s ease;
        font-size: 0.85em;
        user-select: none;
        border: 1px solid transparent;
      }
      .day-chip input {
        display: none;
      }
      .day-chip:hover {
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        opacity: 0.8;
      }
      .day-chip.selected {
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
      }
      .form-actions {
        margin-top: 16px;
      }
      .submit-btn {
        width: 100%;
        padding: 12px 16px;
        border: none;
        border-radius: 8px;
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        font-size: 1em;
        font-weight: 500;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 8px;
        transition: all 0.2s ease;
        font-family: inherit;
      }
      .submit-btn:hover:not(:disabled) {
        filter: brightness(1.1);
      }
      .submit-btn:active:not(:disabled) {
        transform: scale(0.98);
      }
      .submit-btn:disabled {
        opacity: 0.6;
        cursor: not-allowed;
      }
      .submit-btn ha-icon {
        --mdc-icon-size: 20px;
      }
      .spinner {
        width: 18px;
        height: 18px;
        border: 2px solid rgba(255, 255, 255, 0.3);
        border-top-color: #fff;
        border-radius: 50%;
        animation: spin 1s linear infinite;
      }
      @keyframes spin {
        to { transform: rotate(360deg); }
      }
      .hidden {
        display: none !important;
      }
    `;
  }

  _render() {
    const styles = this._getStyles();

    if (this._hass?.user && !this._hass.user.is_admin) {
      this.shadowRoot.innerHTML = `
        <style>${styles}</style>
        <ha-card>
          <div class="card-header">
            <ha-icon icon="mdi:clipboard-plus-outline"></ha-icon>
            <span class="card-title">${this._escapeHtml(this._config.title)}</span>
          </div>
          <div class="form-container">Only administrators can assign tasks.</div>
        </ha-card>
      `;
      return;
    }

    const defaultPerson = this._config.default_person || "";
    const defaultPoints = this._config.default_points || 10;

    const days = [
      { value: 0, label: "Mon" },
      { value: 1, label: "Tue" },
      { value: 2, label: "Wed" },
      { value: 3, label: "Thu" },
      { value: 4, label: "Fri" },
      { value: 5, label: "Sat" },
      { value: 6, label: "Sun" },
    ];

    const personOptions = this._persons
      .map(p => `<option value="${p.id}" ${p.id === defaultPerson ? "selected" : ""}>${this._escapeHtml(p.name)}</option>`)
      .join("");

    const assignedByOptions = this._persons
      .map(p => `<option value="${p.id}">${this._escapeHtml(p.name)}</option>`)
      .join("");

    const dayChips = days
      .map(d => `
        <label class="day-chip" data-day="${d.value}">
          <input type="checkbox" name="day" value="${d.value}" />
          <span>${d.label}</span>
        </label>
      `)
      .join("");

    this.shadowRoot.innerHTML = `
      <style>${styles}</style>
      <ha-card>
        <div class="card-header">
          <ha-icon icon="mdi:clipboard-plus-outline"></ha-icon>
          <span class="card-title">${this._escapeHtml(this._config.title)}</span>
        </div>
        <div class="form-container">
          <!-- Required fields -->
          <div class="form-section">
            <div class="form-row">
              <label for="task_type">Type *</label>
              <select id="task_type">
                ${Object.entries(TASK_TYPES)
                  .map(([value, label]) => `<option value="${value}">${label}</option>`)
                  .join("")}
              </select>
            </div>
            <div class="form-row" id="name-row">
              <label for="name">Name *</label>
              <input type="text" id="name" placeholder="e.g., Clean your room" />
            </div>
            <div class="form-row" id="points-row">
              <label for="points">Points *</label>
              <input type="number" id="points" min="1" value="${defaultPoints}" />
            </div>
            <div class="form-row" id="person-row">
              <label for="person">Assign To *</label>
              <select id="person">
                <option value="">Select a person...</option>
                ${personOptions}
              </select>
            </div>
          </div>

          <!-- Optional fields -->
          <div class="form-section">
            ${this._config.show_assigned_by !== false ? `
              <div class="form-row">
                <label for="assigned_by">Assigned By</label>
                <select id="assigned_by">
                  <option value="">Not specified</option>
                  ${assignedByOptions}
                </select>
              </div>
            ` : '<input type="hidden" id="assigned_by" value="" />'}
            <div class="form-row">
              <label for="due_date">Due Date</label>
              <input type="date" id="due_date" />
            </div>
            <div class="form-row checkbox-row">
              <input type="checkbox" id="up_for_grabs" />
              <label for="up_for_grabs">Up for Grabs (anyone can claim)</label>
            </div>
          </div>

          <!-- Recurrence section -->
          ${this._config.show_recurrence !== false ? `
            <div class="form-section">
              <div class="form-row">
                <label for="recurrence_frequency">Recurrence</label>
                <select id="recurrence_frequency">
                  <option value="">One-time (no recurrence)</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="specific_days">Specific Days</option>
                </select>
              </div>
              <div class="form-row hidden" id="days-picker-container">
                <span class="days-picker-label">Days *</span>
                <div class="day-chips">
                  ${dayChips}
                </div>
              </div>
              <div class="form-row hidden" id="end-date-container">
                <label for="recurrence_end_date">End Date</label>
                <input type="date" id="recurrence_end_date" />
              </div>
            </div>
          ` : ''}

          <!-- Submit button -->
          <div class="form-actions">
            <button class="submit-btn" id="submit-btn">
              <ha-icon icon="mdi:check"></ha-icon>
              <span>Assign Chore</span>
            </button>
          </div>
        </div>
      </ha-card>
    `;

    this._attachEventListeners();
  }

  _attachEventListeners() {
    // Submit button
    const submitBtn = this.shadowRoot.getElementById("submit-btn");
    if (submitBtn) {
      submitBtn.addEventListener("click", () => this._handleSubmit());
    }

    this.shadowRoot.getElementById("task_type").addEventListener("change", () => {
      this._handleTypeChange();
    });

    // Recurrence frequency change
    const frequencySelect = this.shadowRoot.getElementById("recurrence_frequency");
    if (frequencySelect) {
      frequencySelect.addEventListener("change", (e) => {
        this._toggleRecurrenceOptions(e.target.value);
      });
    }

    // Day chip click handlers
    const dayChips = this.shadowRoot.querySelectorAll(".day-chip");
    dayChips.forEach(chip => {
      chip.addEventListener("click", () => {
        const checkbox = chip.querySelector("input");
        checkbox.checked = !checkbox.checked;
        chip.classList.toggle("selected", checkbox.checked);
      });
    });

    // Enter key submits form
    const inputs = this.shadowRoot.querySelectorAll("input, select");
    inputs.forEach(input => {
      input.addEventListener("keypress", (e) => {
        if (e.key === "Enter" && !this._submitting) {
          e.preventDefault();
          this._handleSubmit();
        }
      });
    });
  }

  _getTypeLabel() {
    return TASK_TYPES[this.shadowRoot.getElementById("task_type").value];
  }

  _handleTypeChange() {
    this._updateSubmitLabel();

    // Daily tasks usually repeat every day, so suggest that
    const frequencySelect = this.shadowRoot.getElementById("recurrence_frequency");
    if (!frequencySelect) return;
    const isDaily = this.shadowRoot.getElementById("task_type").value === "daily_task";
    if (isDaily && !frequencySelect.value) {
      frequencySelect.value = "daily";
    } else if (!isDaily && frequencySelect.value === "daily") {
      frequencySelect.value = "";
    }
    this._toggleRecurrenceOptions(frequencySelect.value);
  }

  _updateSubmitLabel() {
    this.shadowRoot.getElementById("submit-btn").innerHTML =
      `<ha-icon icon="mdi:check"></ha-icon><span>Assign ${this._getTypeLabel()}</span>`;
  }

  _toggleRecurrenceOptions(frequency) {
    const daysContainer = this.shadowRoot.getElementById("days-picker-container");
    const endDateContainer = this.shadowRoot.getElementById("end-date-container");

    if (daysContainer) {
      daysContainer.classList.toggle("hidden", frequency !== "specific_days");
    }

    if (endDateContainer) {
      endDateContainer.classList.toggle("hidden", !frequency);
    }
  }

  _validateForm() {
    const errors = [];

    // Clear previous errors
    this.shadowRoot.querySelectorAll(".form-row.error").forEach(el => {
      el.classList.remove("error");
    });
    this.shadowRoot.querySelectorAll(".error-message").forEach(el => {
      el.remove();
    });

    // Required: name
    const name = this.shadowRoot.getElementById("name").value.trim();
    if (!name) {
      errors.push({ field: "name-row", message: "Name is required" });
    }

    // Required: points
    const points = parseInt(this.shadowRoot.getElementById("points").value, 10);
    if (isNaN(points) || points < 1) {
      errors.push({ field: "points-row", message: "Points must be at least 1" });
    }

    // Required: person
    const person = this.shadowRoot.getElementById("person").value;
    if (!person) {
      errors.push({ field: "person-row", message: "Please select a person" });
    }

    // Conditional: days required for specific_days frequency
    const frequency = this.shadowRoot.getElementById("recurrence_frequency")?.value;
    if (frequency === "specific_days") {
      const selectedDays = this._getSelectedDays();
      if (selectedDays.length === 0) {
        errors.push({ field: "days-picker-container", message: "Please select at least one day" });
      }
    }

    // Show errors
    for (const error of errors) {
      const row = this.shadowRoot.getElementById(error.field);
      if (row) {
        row.classList.add("error");
        const errorDiv = document.createElement("div");
        errorDiv.className = "error-message";
        errorDiv.textContent = error.message;
        row.appendChild(errorDiv);
      }
    }

    return errors.length === 0;
  }

  _getSelectedDays() {
    const checkboxes = this.shadowRoot.querySelectorAll('input[name="day"]:checked');
    return Array.from(checkboxes).map(cb => parseInt(cb.value, 10));
  }

  async _handleSubmit() {
    if (this._submitting) return;

    if (!this._validateForm()) {
      return;
    }

    // Build service data
    const typeLabel = this._getTypeLabel();
    const serviceData = {
      task_type: this.shadowRoot.getElementById("task_type").value,
      name: this.shadowRoot.getElementById("name").value.trim(),
      points: parseInt(this.shadowRoot.getElementById("points").value, 10),
      person: this.shadowRoot.getElementById("person").value,
    };

    // Optional: assigned_by
    const assignedBy = this.shadowRoot.getElementById("assigned_by")?.value;
    if (assignedBy) {
      serviceData.assigned_by = assignedBy;
    }

    // Optional: due_date
    const dueDate = this.shadowRoot.getElementById("due_date").value;
    if (dueDate) {
      serviceData.due_date = dueDate;
    }

    // Optional: up_for_grabs
    const upForGrabs = this.shadowRoot.getElementById("up_for_grabs").checked;
    if (upForGrabs) {
      serviceData.up_for_grabs = true;
    }

    // Recurrence options
    const frequency = this.shadowRoot.getElementById("recurrence_frequency")?.value;
    if (frequency) {
      serviceData.recurrence_frequency = frequency;

      if (frequency === "specific_days") {
        serviceData.recurrence_days_of_week = this._getSelectedDays();
      }

      const endDate = this.shadowRoot.getElementById("recurrence_end_date")?.value;
      if (endDate) {
        serviceData.recurrence_end_date = endDate;
      }
    }

    // Update UI for loading state
    this._submitting = true;
    const submitBtn = this.shadowRoot.getElementById("submit-btn");
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<div class="spinner"></div><span>Assigning...</span>';

    try {
      await this._hass.callService(
        "chore_tracker",
        "assign_chore",
        serviceData
      );

      this._showToast(`${typeLabel} assigned successfully!`);
      this._resetForm();
    } catch (err) {
      console.error("Failed to assign task:", err);
      this._showToast(`Failed to assign ${typeLabel.toLowerCase()}: ` + (err.message || "Unknown error"));
    } finally {
      this._submitting = false;
      submitBtn.disabled = false;
      this._updateSubmitLabel();
    }
  }

  _resetForm() {
    this.shadowRoot.getElementById("task_type").value = "chore";

    // Reset text inputs
    this.shadowRoot.getElementById("name").value = "";
    this.shadowRoot.getElementById("points").value = this._config.default_points || 10;
    this.shadowRoot.getElementById("due_date").value = "";

    // Reset person to default or empty
    const personSelect = this.shadowRoot.getElementById("person");
    personSelect.value = this._config.default_person || "";

    // Reset assigned_by
    const assignedBy = this.shadowRoot.getElementById("assigned_by");
    if (assignedBy) {
      assignedBy.value = "";
    }

    // Reset checkbox
    this.shadowRoot.getElementById("up_for_grabs").checked = false;

    // Reset recurrence
    const frequencySelect = this.shadowRoot.getElementById("recurrence_frequency");
    if (frequencySelect) {
      frequencySelect.value = "";
      this._toggleRecurrenceOptions("");
    }

    const endDateInput = this.shadowRoot.getElementById("recurrence_end_date");
    if (endDateInput) {
      endDateInput.value = "";
    }

    // Uncheck all day chips
    this.shadowRoot.querySelectorAll(".day-chip").forEach(chip => {
      const checkbox = chip.querySelector("input");
      checkbox.checked = false;
      chip.classList.remove("selected");
    });

    // Clear any validation errors
    this.shadowRoot.querySelectorAll(".form-row.error").forEach(el => {
      el.classList.remove("error");
    });
    this.shadowRoot.querySelectorAll(".error-message").forEach(el => {
      el.remove();
    });
  }

  _showToast(message) {
    const event = new CustomEvent("hass-notification", {
      detail: { message },
      bubbles: true,
      composed: true,
    });
    this.dispatchEvent(event);
  }

  _escapeHtml(text) {
    if (text === null || text === undefined) return "";
    const div = document.createElement("div");
    div.textContent = String(text);
    return div.innerHTML;
  }
}

/**
 * Config Editor for the Assign Card
 */
class ChoreTrackerAssignCardEditor extends HTMLElement {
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
      .filter(entityId => entityId.startsWith("person."))
      .map(entityId => ({
        id: entityId,
        name: this._hass.states[entityId]?.attributes?.friendly_name ||
          entityId.replace("person.", "").replace(/_/g, " "),
      }));
  }

  _render() {
    const persons = this._getPersonEntities();

    const personOptions = persons
      .map(p => `
        <option value="${p.id}" ${this._config.default_person === p.id ? "selected" : ""}>
          ${this._escapeHtml(p.name)}
        </option>
      `)
      .join("");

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
          font-family: inherit;
        }
        .helper {
          font-size: 0.85em;
          color: var(--secondary-text-color);
          margin-top: 4px;
        }
      </style>

      <div class="form-row">
        <label for="title">Card Title</label>
        <input type="text" id="title"
          value="${this._escapeHtml(this._config.title || "")}"
          placeholder="Assign Chore" />
      </div>

      <div class="form-row">
        <label for="default_person">Default Person</label>
        <select id="default_person">
          <option value="">No default</option>
          ${personOptions}
        </select>
        <div class="helper">Pre-select this person in the form</div>
      </div>

      <div class="form-row">
        <label for="default_points">Default Points</label>
        <input type="number" id="default_points" min="1"
          value="${this._config.default_points || 10}" />
        <div class="helper">Default point value for new chores</div>
      </div>

      <div class="form-row">
        <label for="show_assigned_by">Show "Assigned By" Field</label>
        <select id="show_assigned_by">
          <option value="true" ${this._config.show_assigned_by !== false ? "selected" : ""}>
            Yes
          </option>
          <option value="false" ${this._config.show_assigned_by === false ? "selected" : ""}>
            No
          </option>
        </select>
      </div>

      <div class="form-row">
        <label for="show_recurrence">Show Recurrence Options</label>
        <select id="show_recurrence">
          <option value="true" ${this._config.show_recurrence !== false ? "selected" : ""}>
            Yes
          </option>
          <option value="false" ${this._config.show_recurrence === false ? "selected" : ""}>
            No
          </option>
        </select>
      </div>
    `;

    // Attach change listeners
    const fields = ["title", "default_person", "default_points", "show_assigned_by", "show_recurrence"];
    fields.forEach(id => {
      const el = this.shadowRoot.getElementById(id);
      if (el) {
        el.addEventListener("change", (e) => this._updateConfig(id, e.target.value));
      }
    });
  }

  _updateConfig(key, value) {
    const newConfig = { ...this._config };

    // Type conversions
    if (key === "default_points") {
      value = parseInt(value, 10) || 10;
    }
    if (key === "show_assigned_by" || key === "show_recurrence") {
      value = value === "true";
    }

    if (value === "" || value === undefined) {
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
  }

  _escapeHtml(text) {
    if (text === null || text === undefined) return "";
    const div = document.createElement("div");
    div.textContent = String(text);
    return div.innerHTML;
  }
}

// Register custom elements (with guards to prevent duplicate registration)
if (!customElements.get("chore-tracker-assign-card")) {
  customElements.define("chore-tracker-assign-card", ChoreTrackerAssignCard);
}
if (!customElements.get("chore-tracker-assign-card-editor")) {
  customElements.define("chore-tracker-assign-card-editor", ChoreTrackerAssignCardEditor);
}

console.info(
  "%c CHORE-TRACKER-ASSIGN-CARD %c v1.0.0 ",
  "color: white; background: #9c27b0; font-weight: bold;",
  "color: #9c27b0; background: white; font-weight: bold;"
);
