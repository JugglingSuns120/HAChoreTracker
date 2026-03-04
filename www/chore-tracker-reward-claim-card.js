/**
 * Chore Tracker Reward Claim Card
 * A Lovelace card for claiming rewards with earned points
 *
 * Configuration:
 *   type: custom:chore-tracker-reward-claim-card
 *   title: "Claim Rewards"           # Optional: card title
 *   person: "person.child"           # Optional: pre-select person
 *   show_description: true           # Optional: show reward descriptions
 *   confirm_claim: true              # Optional: require confirmation before claiming
 */

// Register card in picker
window.customCards = window.customCards || [];
window.customCards.push({
  type: "chore-tracker-reward-claim-card",
  name: "Chore Tracker Reward Claim",
  description: "Display and claim available rewards",
  preview: true,
  documentationURL: "https://github.com/yourusername/chore_tracker",
});

class ChoreTrackerRewardClaimCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._rewards = [];
    this._persons = [];
    this._selectedPerson = null;
    this._personPoints = null;
    this._loading = true;
    this._claiming = null; // reward uid being claimed
    this._error = null;
    this._pointsSensorId = null;
    this._lastPointsState = null;
  }

  set hass(hass) {
    const oldHass = this._hass;
    this._hass = hass;

    // Initial load
    if (!oldHass) {
      this._refreshPersons();
      this._findPointsSensor();
      this._fetchData();
      return;
    }

    // Check for points sensor state changes to trigger refresh
    if (this._pointsSensorId && oldHass) {
      const oldState = oldHass.states[this._pointsSensorId];
      const newState = hass.states[this._pointsSensorId];

      if (this._hasStateChanged(oldState, newState)) {
        this._fetchData();
      }
    }
  }

  get hass() {
    return this._hass;
  }

  _hasStateChanged(oldState, newState) {
    if (!oldState || !newState) return true;
    if (oldState.state !== newState.state) return true;
    if (oldState.last_changed !== newState.last_changed) return true;
    return false;
  }

  setConfig(config) {
    this._config = {
      title: "Claim Rewards",
      show_description: true,
      confirm_claim: true,
      ...config,
    };

    if (this._config.person) {
      this._selectedPerson = this._config.person;
    }

    if (this._hass) {
      this._refreshPersons();
      this._findPointsSensor();
      this._fetchData();
    }
  }

  getCardSize() {
    return 3 + Math.min(this._rewards.length, 5);
  }

  static getConfigElement() {
    return document.createElement("chore-tracker-reward-claim-card-editor");
  }

  static getStubConfig() {
    return {
      title: "Claim Rewards",
      show_description: true,
      confirm_claim: true,
    };
  }

  _refreshPersons() {
    if (!this._hass) return;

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

    // Set default person if not already set
    if (!this._selectedPerson && trackedPersons.length > 0) {
      this._selectedPerson = this._config.person || trackedPersons[0].id;
    }
  }

  _findPointsSensor() {
    if (!this._hass || !this._selectedPerson) return;

    // Find the points sensor for the selected person
    const personName = this._selectedPerson.replace("person.", "").toLowerCase();

    for (const entityId of Object.keys(this._hass.states)) {
      if (entityId.startsWith("sensor.") && entityId.includes("points")) {
        const state = this._hass.states[entityId];
        // Check if this sensor belongs to the selected person
        if (state?.attributes?.person_entity_id === this._selectedPerson) {
          this._pointsSensorId = entityId;
          return;
        }
        // Also check by name pattern
        if (entityId.toLowerCase().includes(personName) && entityId.includes("points")) {
          this._pointsSensorId = entityId;
          return;
        }
      }
    }
  }

  async _fetchData() {
    if (!this._hass) return;

    this._loading = true;
    this._error = null;
    this._render();

    try {
      // Fetch available rewards
      const rewardsResponse = await this._hass.callService(
        "chore_tracker",
        "get_rewards",
        { available_only: true },
        undefined,
        false,
        true
      );

      this._rewards = rewardsResponse?.response?.rewards || [];

      // Fetch person points if a person is selected
      if (this._selectedPerson) {
        await this._fetchPersonPoints();
      }

      this._loading = false;
      this._render();
    } catch (err) {
      console.error("Failed to fetch rewards:", err);
      this._error = err.message || "Failed to load rewards";
      this._loading = false;
      this._render();
    }
  }

  async _fetchPersonPoints() {
    if (!this._hass || !this._selectedPerson) {
      this._personPoints = null;
      return;
    }

    try {
      const summaryResponse = await this._hass.callService(
        "chore_tracker",
        "get_person_summary",
        { person: this._selectedPerson },
        undefined,
        false,
        true
      );

      this._personPoints = summaryResponse?.response?.points || null;
    } catch (err) {
      console.error("Failed to fetch person summary:", err);
      this._personPoints = null;
    }
  }

  async _handlePersonChange(newPerson) {
    this._selectedPerson = newPerson;
    this._findPointsSensor();

    // Immediately fetch new person's points
    this._loading = true;
    this._render();

    await this._fetchPersonPoints();

    this._loading = false;
    this._render();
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
        justify-content: space-between;
      }
      .header-left {
        display: flex;
        align-items: center;
        gap: 8px;
      }
      .card-title {
        font-size: 1.2em;
        font-weight: 500;
        color: var(--primary-text-color);
      }
      .header-right {
        display: flex;
        align-items: center;
        gap: 8px;
      }
      .points-badge {
        display: flex;
        align-items: center;
        gap: 4px;
        padding: 6px 12px;
        border-radius: 16px;
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        font-weight: 500;
        font-size: 0.9em;
      }
      .points-badge ha-icon {
        --mdc-icon-size: 18px;
      }
      .points-badge.loading {
        opacity: 0.6;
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
      .card-content {
        padding: 0 16px 16px;
      }
      .person-selector {
        margin-bottom: 16px;
      }
      .person-selector label {
        display: block;
        margin-bottom: 4px;
        font-weight: 500;
        font-size: 0.9em;
        color: var(--primary-text-color);
      }
      .person-selector select {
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
      .person-selector select:focus {
        outline: none;
        border-color: var(--primary-color);
      }
      .no-person-warning {
        padding: 12px;
        background: rgba(255, 152, 0, 0.1);
        border: 1px solid rgba(255, 152, 0, 0.3);
        border-radius: 8px;
        color: #f57c00;
        font-size: 0.9em;
        margin-bottom: 16px;
        display: flex;
        align-items: center;
        gap: 8px;
      }
      .no-person-warning ha-icon {
        --mdc-icon-size: 20px;
      }
      .rewards-list {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }
      .reward-item {
        display: flex;
        align-items: center;
        padding: 12px;
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 12px;
        cursor: pointer;
        transition: all 0.2s ease;
        background: var(--card-background-color);
      }
      .reward-item:hover:not(.disabled):not(.claiming) {
        border-color: var(--primary-color);
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.05);
      }
      .reward-item.disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }
      .reward-item.claiming {
        opacity: 0.7;
        cursor: wait;
      }
      .reward-icon {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 48px;
        height: 48px;
        border-radius: 50%;
        background: linear-gradient(135deg, #ff9800, #ff5722);
        margin-right: 12px;
        flex-shrink: 0;
      }
      .reward-icon ha-icon {
        color: white;
        --mdc-icon-size: 24px;
      }
      .reward-icon.one-time {
        background: linear-gradient(135deg, #9c27b0, #673ab7);
      }
      .reward-info {
        flex: 1;
        min-width: 0;
      }
      .reward-name {
        font-weight: 500;
        color: var(--primary-text-color);
        margin-bottom: 2px;
        display: flex;
        align-items: center;
        gap: 6px;
      }
      .one-time-badge {
        font-size: 0.7em;
        padding: 1px 6px;
        border-radius: 8px;
        background: rgba(156, 39, 176, 0.15);
        color: #7b1fa2;
        font-weight: 500;
      }
      .reward-description {
        font-size: 0.85em;
        color: var(--secondary-text-color);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .reward-cost {
        display: flex;
        align-items: center;
        gap: 4px;
        padding: 6px 12px;
        border-radius: 16px;
        background: var(--secondary-background-color, #f5f5f5);
        font-weight: 600;
        font-size: 0.9em;
        color: var(--primary-text-color);
        margin-left: 12px;
        flex-shrink: 0;
      }
      .reward-cost.affordable {
        background: rgba(76, 175, 80, 0.15);
        color: #2e7d32;
      }
      .reward-cost.expensive {
        background: rgba(244, 67, 54, 0.1);
        color: #c62828;
      }
      .reward-cost ha-icon {
        --mdc-icon-size: 16px;
      }
      .empty-state {
        text-align: center;
        padding: 32px 16px;
        color: var(--secondary-text-color);
      }
      .empty-state ha-icon {
        --mdc-icon-size: 48px;
        opacity: 0.5;
        margin-bottom: 8px;
      }
      .empty-state .message {
        font-size: 1em;
      }
      .loading-state {
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 32px;
      }
      .spinner {
        width: 24px;
        height: 24px;
        border: 3px solid var(--divider-color, #e0e0e0);
        border-top-color: var(--primary-color);
        border-radius: 50%;
        animation: spin 1s linear infinite;
      }
      .spinner-small {
        width: 16px;
        height: 16px;
        border-width: 2px;
      }
      @keyframes spin {
        to { transform: rotate(360deg); }
      }
      .error-state {
        text-align: center;
        padding: 32px 16px;
        color: var(--error-color, #f44336);
      }
      .error-state ha-icon {
        --mdc-icon-size: 48px;
        margin-bottom: 8px;
      }
      .retry-btn {
        margin-top: 8px;
        padding: 8px 16px;
        border: 1px solid var(--primary-color);
        border-radius: 8px;
        background: transparent;
        color: var(--primary-color);
        cursor: pointer;
        font-family: inherit;
      }
      .retry-btn:hover {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.1);
      }
      .confirm-dialog {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: rgba(0, 0, 0, 0.5);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1000;
      }
      .confirm-content {
        background: var(--card-background-color, #fff);
        border-radius: 16px;
        padding: 24px;
        max-width: 320px;
        width: 90%;
        text-align: center;
      }
      .confirm-icon {
        width: 64px;
        height: 64px;
        border-radius: 50%;
        background: linear-gradient(135deg, #ff9800, #ff5722);
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 0 auto 16px;
      }
      .confirm-icon ha-icon {
        color: white;
        --mdc-icon-size: 32px;
      }
      .confirm-title {
        font-size: 1.2em;
        font-weight: 500;
        margin-bottom: 8px;
        color: var(--primary-text-color);
      }
      .confirm-message {
        color: var(--secondary-text-color);
        margin-bottom: 20px;
        line-height: 1.4;
      }
      .confirm-cost {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 8px 16px;
        border-radius: 20px;
        background: var(--secondary-background-color, #f5f5f5);
        font-weight: 600;
        margin-bottom: 20px;
      }
      .confirm-buttons {
        display: flex;
        gap: 12px;
      }
      .confirm-btn {
        flex: 1;
        padding: 12px;
        border: none;
        border-radius: 8px;
        font-size: 1em;
        font-weight: 500;
        cursor: pointer;
        font-family: inherit;
        transition: all 0.2s ease;
      }
      .confirm-btn.cancel {
        background: var(--secondary-background-color, #f5f5f5);
        color: var(--primary-text-color);
      }
      .confirm-btn.cancel:hover {
        background: var(--divider-color, #e0e0e0);
      }
      .confirm-btn.claim {
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
      }
      .confirm-btn.claim:hover {
        filter: brightness(1.1);
      }
      .confirm-btn:disabled {
        opacity: 0.6;
        cursor: not-allowed;
      }
    `;
  }

  _render() {
    const styles = this._getStyles();
    const availablePoints = this._personPoints?.points_available ?? 0;
    const hasPersonSelected = !!this._selectedPerson;
    const hasPointsLoaded = this._personPoints !== null;

    let content = "";

    if (this._loading && this._rewards.length === 0) {
      content = `
        <div class="loading-state">
          <div class="spinner"></div>
        </div>
      `;
    } else if (this._error) {
      content = `
        <div class="error-state">
          <ha-icon icon="mdi:alert-circle"></ha-icon>
          <div class="message">${this._escapeHtml(this._error)}</div>
          <button class="retry-btn" id="retry-btn">Try Again</button>
        </div>
      `;
    } else if (!hasPersonSelected) {
      content = `
        <div class="no-person-warning">
          <ha-icon icon="mdi:account-alert"></ha-icon>
          <span>Select a person to view claimable rewards</span>
        </div>
        <div class="empty-state">
          <ha-icon icon="mdi:gift-outline"></ha-icon>
          <div class="message">Select a person above</div>
        </div>
      `;
    } else if (this._rewards.length === 0) {
      content = `
        <div class="empty-state">
          <ha-icon icon="mdi:gift-off-outline"></ha-icon>
          <div class="message">No rewards available</div>
        </div>
      `;
    } else {
      const rewardItems = this._rewards.map(reward => {
        const canAfford = hasPointsLoaded && availablePoints >= reward.point_cost;
        const isClaiming = this._claiming === reward.uid;
        const isDisabled = !hasPointsLoaded || !canAfford;
        const costClass = !hasPointsLoaded ? "" : (canAfford ? "affordable" : "expensive");
        const itemClass = `reward-item ${isDisabled ? "disabled" : ""} ${isClaiming ? "claiming" : ""}`;
        const isOneTime = reward.repeatable === false;

        return `
          <div class="${itemClass}" data-reward-uid="${reward.uid}" data-cost="${reward.point_cost}">
            <div class="reward-icon ${isOneTime ? "one-time" : ""}">
              <ha-icon icon="${isOneTime ? "mdi:star-circle" : "mdi:gift"}"></ha-icon>
            </div>
            <div class="reward-info">
              <div class="reward-name">
                ${this._escapeHtml(reward.name)}
                ${isOneTime ? '<span class="one-time-badge">One-time</span>' : ""}
              </div>
              ${this._config.show_description && reward.description ? `
                <div class="reward-description">${this._escapeHtml(reward.description)}</div>
              ` : ""}
            </div>
            <div class="reward-cost ${costClass}">
              ${isClaiming ? '<div class="spinner spinner-small"></div>' : `
                <ha-icon icon="mdi:star"></ha-icon>
                <span>${reward.point_cost}</span>
              `}
            </div>
          </div>
        `;
      }).join("");

      content = `
        <div class="rewards-list">
          ${rewardItems}
        </div>
      `;
    }

    const personOptions = this._persons
      .map(p => `<option value="${p.id}" ${p.id === this._selectedPerson ? "selected" : ""}>${this._escapeHtml(p.name)}</option>`)
      .join("");

    const pointsDisplay = this._loading
      ? '<div class="spinner spinner-small"></div>'
      : (hasPointsLoaded ? availablePoints : "—");

    this.shadowRoot.innerHTML = `
      <style>${styles}</style>
      <ha-card>
        <div class="card-header">
          <div class="header-left">
            <ha-icon icon="mdi:gift"></ha-icon>
            <span class="card-title">${this._escapeHtml(this._config.title)}</span>
          </div>
          <div class="header-right">
            <div class="points-badge ${this._loading ? "loading" : ""}">
              <ha-icon icon="mdi:star"></ha-icon>
              <span>${pointsDisplay}</span>
            </div>
            <button class="refresh-btn" id="refresh-btn" title="Refresh">
              <ha-icon icon="mdi:refresh"></ha-icon>
            </button>
          </div>
        </div>
        <div class="card-content">
          <div class="person-selector">
            <label for="person-select">Claiming as:</label>
            <select id="person-select">
              <option value="">Select a person...</option>
              ${personOptions}
            </select>
          </div>
          ${content}
        </div>
      </ha-card>
    `;

    this._attachEventListeners();
  }

  _attachEventListeners() {
    // Person selector change
    const personSelect = this.shadowRoot.getElementById("person-select");
    if (personSelect) {
      personSelect.addEventListener("change", (e) => {
        this._handlePersonChange(e.target.value);
      });
    }

    // Refresh button
    const refreshBtn = this.shadowRoot.getElementById("refresh-btn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => this._fetchData());
    }

    // Retry button
    const retryBtn = this.shadowRoot.getElementById("retry-btn");
    if (retryBtn) {
      retryBtn.addEventListener("click", () => this._fetchData());
    }

    // Reward item clicks
    const rewardItems = this.shadowRoot.querySelectorAll(".reward-item:not(.disabled):not(.claiming)");
    rewardItems.forEach(item => {
      item.addEventListener("click", () => {
        const rewardUid = item.dataset.rewardUid;
        const reward = this._rewards.find(r => r.uid === rewardUid);
        if (reward) {
          if (this._config.confirm_claim) {
            this._showConfirmDialog(reward);
          } else {
            this._claimReward(reward);
          }
        }
      });
    });
  }

  _showConfirmDialog(reward) {
    const availablePoints = this._personPoints?.points_available ?? 0;
    const personName = this._persons.find(p => p.id === this._selectedPerson)?.name || "Unknown";
    const isOneTime = reward.repeatable === false;

    const dialog = document.createElement("div");
    dialog.className = "confirm-dialog";
    dialog.innerHTML = `
      <div class="confirm-content">
        <div class="confirm-icon">
          <ha-icon icon="${isOneTime ? "mdi:star-circle" : "mdi:gift"}"></ha-icon>
        </div>
        <div class="confirm-title">Claim Reward?</div>
        <div class="confirm-message">
          <strong>${this._escapeHtml(reward.name)}</strong><br>
          for ${this._escapeHtml(personName)}
          ${isOneTime ? '<br><em style="color: #7b1fa2; font-size: 0.9em;">This is a one-time reward</em>' : ""}
        </div>
        <div class="confirm-cost">
          <ha-icon icon="mdi:star"></ha-icon>
          <span>${reward.point_cost} points</span>
        </div>
        <div style="color: var(--secondary-text-color); font-size: 0.9em; margin-bottom: 16px;">
          Balance after: ${availablePoints - reward.point_cost} points
        </div>
        <div class="confirm-buttons">
          <button class="confirm-btn cancel" id="cancel-btn">Cancel</button>
          <button class="confirm-btn claim" id="claim-btn">Claim</button>
        </div>
      </div>
    `;

    this.shadowRoot.appendChild(dialog);

    // Event listeners for dialog buttons
    const cancelBtn = dialog.querySelector("#cancel-btn");
    const claimBtn = dialog.querySelector("#claim-btn");

    cancelBtn.addEventListener("click", () => {
      dialog.remove();
    });

    claimBtn.addEventListener("click", async () => {
      claimBtn.disabled = true;
      claimBtn.innerHTML = '<div class="spinner spinner-small"></div>';
      await this._claimReward(reward);
      dialog.remove();
    });

    // Click outside to close
    dialog.addEventListener("click", (e) => {
      if (e.target === dialog) {
        dialog.remove();
      }
    });
  }

  async _claimReward(reward) {
    if (!this._hass || !this._selectedPerson || this._claiming) return;

    this._claiming = reward.uid;
    this._render();

    try {
      await this._hass.callService(
        "chore_tracker",
        "claim_reward",
        {
          reward_uid: reward.uid,
          person: this._selectedPerson,
        }
      );

      this._showToast(`Claimed: ${reward.name}!`);

      // Refresh data after a short delay
      setTimeout(() => this._fetchData(), 500);
    } catch (err) {
      console.error("Failed to claim reward:", err);
      this._showToast("Failed to claim reward: " + (err.message || "Unknown error"));
      this._claiming = null;
      this._render();
    }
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
 * Config Editor for the Reward Claim Card
 */
class ChoreTrackerRewardClaimCardEditor extends HTMLElement {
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
        <option value="${p.id}" ${this._config.person === p.id ? "selected" : ""}>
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
          placeholder="Claim Rewards" />
      </div>

      <div class="form-row">
        <label for="person">Default Person</label>
        <select id="person">
          <option value="">No default (show selector)</option>
          ${personOptions}
        </select>
        <div class="helper">Pre-select this person for claiming</div>
      </div>

      <div class="form-row">
        <label for="show_description">Show Descriptions</label>
        <select id="show_description">
          <option value="true" ${this._config.show_description !== false ? "selected" : ""}>
            Yes
          </option>
          <option value="false" ${this._config.show_description === false ? "selected" : ""}>
            No
          </option>
        </select>
      </div>

      <div class="form-row">
        <label for="confirm_claim">Require Confirmation</label>
        <select id="confirm_claim">
          <option value="true" ${this._config.confirm_claim !== false ? "selected" : ""}>
            Yes
          </option>
          <option value="false" ${this._config.confirm_claim === false ? "selected" : ""}>
            No
          </option>
        </select>
        <div class="helper">Show confirmation dialog before claiming</div>
      </div>
    `;

    // Attach change listeners
    const fields = ["title", "person", "show_description", "confirm_claim"];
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
    if (key === "show_description" || key === "confirm_claim") {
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
if (!customElements.get("chore-tracker-reward-claim-card")) {
  customElements.define("chore-tracker-reward-claim-card", ChoreTrackerRewardClaimCard);
}
if (!customElements.get("chore-tracker-reward-claim-card-editor")) {
  customElements.define("chore-tracker-reward-claim-card-editor", ChoreTrackerRewardClaimCardEditor);
}

console.info(
  "%c CHORE-TRACKER-REWARD-CLAIM-CARD %c v1.0.0 ",
  "color: white; background: #ff9800; font-weight: bold;",
  "color: #ff9800; background: white; font-weight: bold;"
);
