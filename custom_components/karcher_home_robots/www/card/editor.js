import { LitElement, html } from "../lit-core.js";
import { tr, setLang } from "./i18n.js";
import { editorFormData, configFromEditorForm, _EDITOR_COMPANIONS } from "./derive.js";

// The editor renders one <ha-form> so HA owns every control. HA removed the
// internal elements it used to hand-build (ha-textfield, ha-formfield), which
// left an input-less height field and unlabelled toggles.

const _entity = (name, domain, required = false) => ({
  name, required, selector: { entity: { domain } },
});

const _SCHEMA = [
  _entity("vacuum_entity", "vacuum", true),
  { name: "card_height", selector: { number: { min: 320, mode: "box" } } },
  { name: "show_debug", selector: { boolean: {} } },
  { name: "ha_look", selector: { boolean: {} } },
  {
    name: "advanced", type: "expandable", flatten: true,
    schema: _EDITOR_COMPANIONS.map(({ key, domain }) => _entity(key, domain)),
  },
];

const _LABELS = {
  vacuum_entity: "Vacuum entity",
  card_height: "Card height (px)",
  show_debug: "Show debug info footer (version, state, map)",
  ha_look: "Use the Home Assistant look (theme colours and fonts)",
  advanced: "Advanced — entity overrides",
  ...Object.fromEntries(_EDITOR_COMPANIONS.map(({ key, label }) => [key, label])),
};

class KarcherVacuumCardEditor extends LitElement {
  static properties = {
    hass: { attribute: false },
    _config: { state: true },
  };

  constructor() {
    super();
    this.hass = null;
    this._config = {};
  }

  // HA calls setConfig imperatively; _config is reactive so this re-renders.
  setConfig(config) {
    this._config = { ...config };
  }

  _computeLabel = (schema) => (_LABELS[schema.name] ? tr(_LABELS[schema.name]) : "");

  _computeHelper = (schema) =>
    (schema.name === "card_height" ? tr("Auto (fills Panel view)") : undefined);

  _onFormChange(e) {
    this._config = configFromEditorForm(this._config, e.detail.value);
    this.dispatchEvent(new CustomEvent("config-changed", {
      detail: { config: this._config }, bubbles: true, composed: true,
    }));
  }

  render() {
    setLang(this.hass);
    return html`
      <ha-form
        .hass=${this.hass}
        .data=${editorFormData(this._config)}
        .schema=${_SCHEMA}
        .computeLabel=${this._computeLabel}
        .computeHelper=${this._computeHelper}
        @value-changed=${(e) => this._onFormChange(e)}
      ></ha-form>`;
  }
}

if (!customElements.get("karcher-vacuum-card-editor")) {
  customElements.define("karcher-vacuum-card-editor", KarcherVacuumCardEditor);
}
