/**
 * Chore Tracker Reward Approval Card
 * A Lovelace card for parents to approve or deny pending reward claims
 *
 * Configuration:
 *   type: custom:chore-tracker-reward-approval-card
 *   title: "Reward Approvals"      # Optional: card title
 *   person: "person.child"         # Optional: filter claims by person
 *   approver: "person.parent"      # Optional: default approver for quick approve
 *   show_deny: true                # Optional: show deny button (default: true)
 */

// Register card in picker
window.customCards = window.customCards || [];
window.customCards.push({
  type: "chore-tracker-reward-approval-card",
  name: "Chore Tracker Reward Approval",
  description: "Approve or deny pending reward claims",
  preview: true,
  documentationURL: "https://github.com/yourusername/chore_tracker",
});

class ChoreTrackerRewardApprovalCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._claims = [];
    this._persons = [];
    this._filterPerson = null;
    this._loading = true;
    this._processing = null; // claim uid being processed
    this._error = null;
  }

  set hass(hass) {
    const oldHass = this._hass;
    this._hass = hass;

    // Initial load
    if (!oldHass) {
      this._refreshPersons();
      this._fetchClaims();
      return;
    }

    // Check for state changes that might indicate new claims
    // Look for changes in any points sensor
    for (const entityId of Object.keys(hass.states)) {
      if (entityId.startsWith("sensor.") && entityId.includes("points")) {
        const oldState = oldHass.states[entityId];
        const newState = hass.states[entityId];
        if (this._hasStateChanged(oldState, newState)) {
          this._fetchClaims();
          return;
        }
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
      title: "Reward Approvals",
      show_deny: true,
      ...config,
    };

    if (this._config.person) {
      this._filterPerson = this._config.person;
    }

    if (this._hass) {
      this._refreshPersons();
      this._fetchClaims();
    }
  }

  getCardSize() {
    return 2 + Math.min(this._claims.length, 5);
  }

  static getConfigElement() {
    return document.createElement("chore-tracker-reward-approval-card-editor");
  }

  static getStubConfig() {
    return {
      title: "Reward Approvals",
      show_deny: true,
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
  }

  _getPersonName(personEntityId) {
    const person = this._persons.find(p => p.id === personEntityId);
    if (person) return person.name;

    const state = this._hass?.states[personEntityId];
    return state?.attributes?.friendly_name ||
      personEntityId.replace("person.", "").replace(/_/g, " ");
  }

  async _fetchClaims() {
    if (!this._hass) return;

    this._loading = true;
    this._error = null;
    this._render();

    try {
      const serviceData = { pending_only: true };
      if (this._filterPerson) {
        serviceData.person = this._filterPerson;
      }

      const response = await this._hass.callService(
        "chore_tracker",
        "get_reward_claims",
        serviceData,
        undefined,
        false,
        true
      );

      this._claims = response?.response?.claims || [];
      this._loading = false;
      this._render();
    } catch (err) {
      console.error("Failed to fetch reward claims:", err);
      this._error = err.message || "Failed to load claims";
      this._loading = false;
      this._render();
    }
  }

  _formatTimeAgo(isoString) {
    const date = new Date(isoString);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return "just now";
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays === 1) return "yesterday";
    return `${diffDays}d ago`;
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
      .pending-badge {
        display: flex;
        align-items: center;
        gap: 4px;
        padding: 4px 10px;
        border-radius: 12px;
        background: var(--warning-color, #ff9800);
        color: white;
        font-weight: 500;
        font-size: 0.85em;
      }
      .pending-badge.empty {
        background: var(--success-color, #4caf50);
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
      .filter-row {
        margin-bottom: 12px;
      }
      .filter-row select {
        width: 100%;
        padding: 8px 12px;
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 8px;
        box-sizing: border-box;
        background: var(--card-background-color);
        color: var(--primary-text-color);
        font-size: 0.95em;
        font-family: inherit;
      }
      .filter-row select:focus {
        outline: none;
        border-color: var(--primary-color);
      }
      .claims-list {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      .claim-item {
        display: flex;
        flex-direction: column;
        padding: 14px;
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 12px;
        background: var(--card-background-color);
        transition: all 0.2s ease;
      }
      .claim-item.processing {
        opacity: 0.6;
      }
      .claim-top {
        display: flex;
        align-items: flex-start;
        gap: 12px;
        margin-bottom: 12px;
      }
      .claim-icon {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 44px;
        height: 44px;
        border-radius: 50%;
        background: linear-gradient(135deg, #ff9800, #ff5722);
        flex-shrink: 0;
      }
      .claim-icon ha-icon {
        color: white;
        --mdc-icon-size: 22px;
      }
      .claim-info {
        flex: 1;
        min-width: 0;
      }
      .claim-reward-name {
        font-weight: 500;
        color: var(--primary-text-color);
        margin-bottom: 4px;
        display: flex;
        align-items: center;
        gap: 8px;
      }
      .claim-points {
        display: inline-flex;
        align-items: center;
        gap: 3px;
        padding: 2px 8px;
        border-radius: 10px;
        background: var(--secondary-background-color, #f5f5f5);
        font-size: 0.8em;
        font-weight: 500;
        color: var(--primary-text-color);
      }
      .claim-points ha-icon {
        --mdc-icon-size: 14px;
        color: #ffc107;
      }
      .claim-meta {
        font-size: 0.85em;
        color: var(--secondary-text-color);
      }
      .claim-claimant {
        font-weight: 500;
        color: var(--primary-text-color);
      }
      .claim-actions {
        display: flex;
        gap: 8px;
      }
      .action-btn {
        flex: 1;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        padding: 10px 16px;
        border: none;
        border-radius: 8px;
        font-size: 0.9em;
        font-weight: 500;
        cursor: pointer;
        font-family: inherit;
        transition: all 0.2s ease;
      }
      .action-btn:disabled {
        opacity: 0.6;
        cursor: not-allowed;
      }
      .action-btn ha-icon {
        --mdc-icon-size: 18px;
      }
      .action-btn.approve {
        background: var(--success-color, #4caf50);
        color: white;
      }
      .action-btn.approve:hover:not(:disabled) {
        filter: brightness(1.1);
      }
      .action-btn.deny {
        background: var(--error-color, #f44336);
        color: white;
      }
      .action-btn.deny:hover:not(:disabled) {
        filter: brightness(1.1);
      }
      .empty-state {
        text-align: center;
        padding: 32px 16px;
        color: var(--secondary-text-color);
      }
      .empty-state ha-icon {
        --mdc-icon-size: 48px;
        color: var(--success-color, #4caf50);
        margin-bottom: 8px;
      }
      .empty-state .message {
        font-size: 1em;
        margin-bottom: 4px;
      }
      .empty-state .sub-message {
        font-size: 0.85em;
        opacity: 0.8;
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
        max-width: 340px;
        width: 90%;
        text-align: center;
      }
      .confirm-icon {
        width: 56px;
        height: 56px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 0 auto 16px;
      }
      .confirm-icon.approve {
        background: var(--success-color, #4caf50);
      }
      .confirm-icon.deny {
        background: var(--error-color, #f44336);
      }
      .confirm-icon ha-icon {
        color: white;
        --mdc-icon-size: 28px;
      }
      .confirm-title {
        font-size: 1.1em;
        font-weight: 500;
        margin-bottom: 8px;
        color: var(--primary-text-color);
      }
      .confirm-message {
        color: var(--secondary-text-color);
        margin-bottom: 16px;
        line-height: 1.4;
        font-size: 0.95em;
      }
      .approver-select {
        width: 100%;
        padding: 10px 12px;
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 8px;
        box-sizing: border-box;
        background: var(--card-background-color);
        color: var(--primary-text-color);
        font-size: 1em;
        font-family: inherit;
        margin-bottom: 16px;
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
      .confirm-btn.action {
        color: white;
      }
      .confirm-btn.action.approve {
        background: var(--success-color, #4caf50);
      }
      .confirm-btn.action.deny {
        background: var(--error-color, #f44336);
      }
      .confirm-btn.action:hover {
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
    const pendingCount = this._claims.length;

    let content = "";

    if (this._loading && this._claims.length === 0) {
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
    } else if (this._claims.length === 0) {
      content = `
        <div class="empty-state">
          <ha-icon icon="mdi:check-circle"></ha-icon>
          <div class="message">No pending claims</div>
          <div class="sub-message">All reward claims have been processed</div>
        </div>
      `;
    } else {
      const claimItems = this._claims.map(claim => {
        const isProcessing = this._processing === claim.uid;
        const claimantName = this._getPersonName(claim.claimant_person);
        const timeAgo = this._formatTimeAgo(claim.claimed_at);

        return `
          <div class="claim-item ${isProcessing ? "processing" : ""}" data-claim-uid="${claim.uid}">
            <div class="claim-top">
              <div class="claim-icon">
                <ha-icon icon="mdi:gift"></ha-icon>
              </div>
              <div class="claim-info">
                <div class="claim-reward-name">
                  ${this._escapeHtml(claim.reward_name)}
                  <span class="claim-points">
                    <ha-icon icon="mdi:star"></ha-icon>
                    ${claim.point_cost || "?"}
                  </span>
                </div>
                <div class="claim-meta">
                  Claimed by <span class="claim-claimant">${this._escapeHtml(claimantName)}</span> &bull; ${timeAgo}
                </div>
              </div>
            </div>
            <div class="claim-actions">
              <button class="action-btn approve" data-action="approve" data-uid="${claim.uid}" ${isProcessing ? "disabled" : ""}>
                ${isProcessing ? '<div class="spinner spinner-small"></div>' : '<ha-icon icon="mdi:check"></ha-icon>'}
                Approve
              </button>
              ${this._config.show_deny ? `
                <button class="action-btn deny" data-action="deny" data-uid="${claim.uid}" ${isProcessing ? "disabled" : ""}>
                  <ha-icon icon="mdi:close"></ha-icon>
                  Deny
                </button>
              ` : ""}
            </div>
          </div>
        `;
      }).join("");

      content = `
        <div class="claims-list">
          ${claimItems}
        </div>
      `;
    }

    // Filter dropdown (only if not pre-configured)
    let filterHtml = "";
    if (!this._config.person && this._persons.length > 0) {
      const personOptions = this._persons
        .map(p => `<option value="${p.id}" ${p.id === this._filterPerson ? "selected" : ""}>${this._escapeHtml(p.name)}</option>`)
        .join("");

      filterHtml = `
        <div class="filter-row">
          <select id="filter-select">
            <option value="">All pending claims</option>
            ${personOptions}
          </select>
        </div>
      `;
    }

    this.shadowRoot.innerHTML = `
      <style>${styles}</style>
      <ha-card>
        <div class="card-header">
          <div class="header-left">
            <ha-icon icon="mdi:clipboard-check-outline"></ha-icon>
            <span class="card-title">${this._escapeHtml(this._config.title)}</span>
          </div>
          <div class="header-right">
            <div class="pending-badge ${pendingCount === 0 ? "empty" : ""}">
              ${pendingCount === 0 ? "All done" : `${pendingCount} pending`}
            </div>
            <button class="refresh-btn" id="refresh-btn" title="Refresh">
              <ha-icon icon="mdi:refresh"></ha-icon>
            </button>
          </div>
        </div>
        <div class="card-content">
          ${filterHtml}
          ${content}
        </div>
      </ha-card>
    `;

    this._attachEventListeners();
  }

  _attachEventListeners() {
    // Filter selector change
    const filterSelect = this.shadowRoot.getElementById("filter-select");
    if (filterSelect) {
      filterSelect.addEventListener("change", (e) => {
        this._filterPerson = e.target.value || null;
        this._fetchClaims();
      });
    }

    // Refresh button
    const refreshBtn = this.shadowRoot.getElementById("refresh-btn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => this._fetchClaims());
    }

    // Retry button
    const retryBtn = this.shadowRoot.getElementById("retry-btn");
    if (retryBtn) {
      retryBtn.addEventListener("click", () => this._fetchClaims());
    }

    // Action buttons
    const actionBtns = this.shadowRoot.querySelectorAll(".action-btn");
    actionBtns.forEach(btn => {
      btn.addEventListener("click", () => {
        const action = btn.dataset.action;
        const claimUid = btn.dataset.uid;
        const claim = this._claims.find(c => c.uid === claimUid);

        if (!claim) return;

        if (action === "approve") {
          this._handleApprove(claim);
        } else if (action === "deny") {
          this._showDenyConfirmation(claim);
        }
      });
    });
  }

  _handleApprove(claim) {
    // If default approver is configured, approve immediately
    if (this._config.approver) {
      this._approveReward(claim, this._config.approver);
    } else {
      // Show approver selection dialog
      this._showApproverSelection(claim);
    }
  }

  _showApproverSelection(claim) {
    const claimantName = this._getPersonName(claim.claimant_person);

    const dialog = document.createElement("div");
    dialog.className = "confirm-dialog";

    const personOptions = this._persons
      .map(p => `<option value="${p.id}">${this._escapeHtml(p.name)}</option>`)
      .join("");

    dialog.innerHTML = `
      <div class="confirm-content">
        <div class="confirm-icon approve">
          <ha-icon icon="mdi:check"></ha-icon>
        </div>
        <div class="confirm-title">Approve Reward</div>
        <div class="confirm-message">
          Approve <strong>${this._escapeHtml(claim.reward_name)}</strong>
          for ${this._escapeHtml(claimantName)}?
        </div>
        <select class="approver-select" id="approver-select">
          <option value="">Select approver...</option>
          ${personOptions}
        </select>
        <div class="confirm-buttons">
          <button class="confirm-btn cancel" id="cancel-btn">Cancel</button>
          <button class="confirm-btn action approve" id="confirm-btn" disabled>Approve</button>
        </div>
      </div>
    `;

    this.shadowRoot.appendChild(dialog);

    const approverSelect = dialog.querySelector("#approver-select");
    const cancelBtn = dialog.querySelector("#cancel-btn");
    const confirmBtn = dialog.querySelector("#confirm-btn");

    // Enable confirm button when approver is selected
    approverSelect.addEventListener("change", () => {
      confirmBtn.disabled = !approverSelect.value;
    });

    cancelBtn.addEventListener("click", () => {
      dialog.remove();
    });

    confirmBtn.addEventListener("click", async () => {
      const approver = approverSelect.value;
      if (!approver) return;

      confirmBtn.disabled = true;
      confirmBtn.innerHTML = '<div class="spinner spinner-small"></div>';
      await this._approveReward(claim, approver);
      dialog.remove();
    });

    // Click outside to close
    dialog.addEventListener("click", (e) => {
      if (e.target === dialog) {
        dialog.remove();
      }
    });
  }

  _showDenyConfirmation(claim) {
    const claimantName = this._getPersonName(claim.claimant_person);

    const dialog = document.createElement("div");
    dialog.className = "confirm-dialog";
    dialog.innerHTML = `
      <div class="confirm-content">
        <div class="confirm-icon deny">
          <ha-icon icon="mdi:close"></ha-icon>
        </div>
        <div class="confirm-title">Deny Reward?</div>
        <div class="confirm-message">
          Deny <strong>${this._escapeHtml(claim.reward_name)}</strong>
          for ${this._escapeHtml(claimantName)}?<br><br>
          <em style="font-size: 0.9em;">The points will be refunded.</em>
        </div>
        <div class="confirm-buttons">
          <button class="confirm-btn cancel" id="cancel-btn">Cancel</button>
          <button class="confirm-btn action deny" id="confirm-btn">Deny</button>
        </div>
      </div>
    `;

    this.shadowRoot.appendChild(dialog);

    const cancelBtn = dialog.querySelector("#cancel-btn");
    const confirmBtn = dialog.querySelector("#confirm-btn");

    cancelBtn.addEventListener("click", () => {
      dialog.remove();
    });

    confirmBtn.addEventListener("click", async () => {
      confirmBtn.disabled = true;
      confirmBtn.innerHTML = '<div class="spinner spinner-small"></div>';
      await this._denyReward(claim);
      dialog.remove();
    });

    // Click outside to close
    dialog.addEventListener("click", (e) => {
      if (e.target === dialog) {
        dialog.remove();
      }
    });
  }

  async _approveReward(claim, approverEntityId) {
    if (!this._hass || this._processing) return;

    this._processing = claim.uid;
    this._render();

    try {
      await this._hass.callService(
        "chore_tracker",
        "approve_reward",
        {
          claim_uid: claim.uid,
          approver: approverEntityId,
        }
      );

      this._showToast(`Approved: ${claim.reward_name}`);

      // Optimistic update - remove from list
      this._claims = this._claims.filter(c => c.uid !== claim.uid);
      this._processing = null;
      this._render();

      // Refresh after delay to ensure consistency
      setTimeout(() => this._fetchClaims(), 500);
    } catch (err) {
      console.error("Failed to approve reward:", err);
      this._showToast("Failed to approve: " + (err.message || "Unknown error"));
      this._processing = null;
      this._render();
    }
  }

  async _denyReward(claim) {
    if (!this._hass || this._processing) return;

    this._processing = claim.uid;
    this._render();

    try {
      await this._hass.callService(
        "chore_tracker",
        "deny_reward",
        {
          claim_uid: claim.uid,
        }
      );

      this._showToast(`Denied: ${claim.reward_name} (points refunded)`);

      // Optimistic update - remove from list
      this._claims = this._claims.filter(c => c.uid !== claim.uid);
      this._processing = null;
      this._render();

      // Refresh after delay to ensure consistency
      setTimeout(() => this._fetchClaims(), 500);
    } catch (err) {
      console.error("Failed to deny reward:", err);
      this._showToast("Failed to deny: " + (err.message || "Unknown error"));
      this._processing = null;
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
 * Config Editor for the Reward Approval Card
 */
class ChoreTrackerRewardApprovalCardEditor extends HTMLElement {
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

    const approverOptions = persons
      .map(p => `
        <option value="${p.id}" ${this._config.approver === p.id ? "selected" : ""}>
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
          placeholder="Reward Approvals" />
      </div>

      <div class="form-row">
        <label for="person">Filter by Claimant</label>
        <select id="person">
          <option value="">Show all pending claims</option>
          ${personOptions}
        </select>
        <div class="helper">Only show claims from this person</div>
      </div>

      <div class="form-row">
        <label for="approver">Default Approver</label>
        <select id="approver">
          <option value="">Ask each time</option>
          ${approverOptions}
        </select>
        <div class="helper">Skip approver selection for one-click approval</div>
      </div>

      <div class="form-row">
        <label for="show_deny">Show Deny Button</label>
        <select id="show_deny">
          <option value="true" ${this._config.show_deny !== false ? "selected" : ""}>
            Yes
          </option>
          <option value="false" ${this._config.show_deny === false ? "selected" : ""}>
            No
          </option>
        </select>
      </div>
    `;

    // Attach change listeners
    const fields = ["title", "person", "approver", "show_deny"];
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
    if (key === "show_deny") {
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
if (!customElements.get("chore-tracker-reward-approval-card")) {
  customElements.define("chore-tracker-reward-approval-card", ChoreTrackerRewardApprovalCard);
}
if (!customElements.get("chore-tracker-reward-approval-card-editor")) {
  customElements.define("chore-tracker-reward-approval-card-editor", ChoreTrackerRewardApprovalCardEditor);
}

console.info(
  "%c CHORE-TRACKER-REWARD-APPROVAL-CARD %c v1.0.0 ",
  "color: white; background: #4caf50; font-weight: bold;",
  "color: #4caf50; background: white; font-weight: bold;"
);
