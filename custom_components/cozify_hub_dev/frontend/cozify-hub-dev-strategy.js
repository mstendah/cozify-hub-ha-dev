/*
 * Cozify Hub (dev): a ready-made dashboard.
 *
 * Served by the integration and loaded on every page. From Home Assistant 2026.5
 * it is offered under Community dashboards when adding a dashboard. On older
 * versions use:   strategy:
 *                   type: custom:cozify-hub-dev
 *
 * Options (Edit dashboard -> the strategy editor, or YAML):
 *   advanced: false   true adds the Rules, Technology and Diagnostics tabs
 *   luxury:   true    glowing cards when button-card is installed (Marketplace);
 *                     built-in tile cards otherwise
 *   language:         sv / fi / en (empty: the language of Home Assistant; any other language shows English)
 *   entry_id:         which hub, when there are several
 *
 * Devices are grouped by their Home Assistant area. The entities are looked up
 * with the websocket command cozify_hub_dev/dashboard, so renaming entities,
 * devices or areas does not break the dashboard.
 */
const TYPE = "cozify-hub-dev";
const DOMAIN = "cozify_hub_dev";
const NAME = "Cozify Hub (dev)";

const STR = {
  en: {
    not_answering: "{0} not answering", unnamed: "Unnamed device", today: "today", active_now: "Active now", cloud_login: "Cloud login", from_meter: "from the electricity meter", now: "now", seen: "last seen", local: "local", cloud: "cloud relay", full: "full control", ro_mode: "read-only", lights_on_sub: "{0} of {1} on",
    home: "Home", sensors: "Sensors", rules: "Rules", tech: "Technology", diagnostics: "Diagnostics",
    other: "Other", scenes: "Scenes", lights_on: "Lights", power_now: "Power", offline: "Offline",
    all_ok: "all reachable", of_devices: "of {0} devices", of_lights: "of {0} lights", sockets: "metering devices",
    on: "On", off: "Off", open: "Open", closed: "Closed", opening: "Opening", closing: "Closing",
    heating: "Heating", cooling: "Cooling", idle: "Idle", unavailable: "Unavailable",
    no_controls: "Nothing to control here. The measurements are on the Sensors tab.",
    no_sensors: "No sensors found.", no_rules: "No rules on this hub.",
    rules_help: "Rules run in the hub itself, also when Home Assistant is down. Switching one off here switches it off in the hub.",
    read_only: "Read-only", read_only_note: "This hub is read-only: the dashboard shows states but cannot control anything. Turn it off under Settings.",
    settings: "Settings", set_features: "Features", set_more: "More", read_only_d: "Blocks every write to the hub. Dashboards and automations can still read everything.",
    set_configure: "Change settings", set_configure_d: "Address, curtain direction, known appliances", report_problem_d: "A finished mail to support", set_repairs: "Notices and repairs",
    set_repairs_d: "Things that need your attention", set_note: "Switching read-only mode on or off reloads the integration for a moment.",
    hub: "Hub", host: "Address", connection: "Connection", access_mode: "Access", version: "Firmware", spec_revision: "API revision",
    hubkey: "HubKey valid until", hubkey_label: "HubKey", token: "Cloud login valid until", days_left: "{0} days left", renewed: "renewed automatically",
    appliances: "Known appliances", invert: "Curtains reversed", yes: "yes", no: "no", connection_7d: "Connection, 7 days",
    devices: "Devices", device: "Device", area: "Room", status: "Status", battery: "Battery", last_seen: "Last seen",
    reachable: "reachable", unreachable: "unreachable", battery_low: "low", battery_ok: "OK",
    problems: "Needs attention", no_problems: "Everything is reachable and no battery is low.", report_problem: "Report a problem",
    no_hub: "No Cozify HUB found. Add the integration first.",
    opt_advanced: "Advanced: Rules, Technology and Diagnostics tabs", opt_luxury: "Luxury cards (needs button-card from the Marketplace)",
    opt_entry_id: "Hub", opt_language: "Language (empty: same as Home Assistant)",
    strategy_desc: "Rooms with lights, switches, climate, curtains and sensors. Switch on Advanced for rules, technology and diagnostics.",
  },
  sv: {
    not_answering: "{0} svarar inte", unnamed: "Namnlös enhet", today: "idag", active_now: "Aktiva nu", cloud_login: "Molninloggning", from_meter: "från elmätaren", now: "nu", seen: "senast", local: "lokal", cloud: "via molnet", full: "full kontroll", ro_mode: "skrivskyddad", lights_on_sub: "{0} av {1} tända",
    home: "Hem", sensors: "Sensorer", rules: "Regler", tech: "Teknik", diagnostics: "Diagnostik",
    other: "Övrigt", scenes: "Scener", lights_on: "Lampor", power_now: "Effekt", offline: "Offline",
    all_ok: "alla nåbara", of_devices: "av {0} enheter", of_lights: "av {0} lampor", sockets: "mätande enheter",
    on: "På", off: "Av", open: "Öppen", closed: "Stängd", opening: "Öppnas", closing: "Stängs",
    heating: "Värmer", cooling: "Kyler", idle: "Vilar", unavailable: "Ej tillgänglig",
    no_controls: "Inget att styra här. Mätvärdena finns under fliken Sensorer.",
    no_sensors: "Inga sensorer hittades.", no_rules: "Inga regler på den här hubben.",
    rules_help: "Reglerna körs i själva hubben, även när Home Assistant är nere. Stänger du av en här stängs den av i hubben.",
    read_only: "Skrivskyddad", read_only_note: "Hubben är skrivskyddad: panelen visar lägen men kan inte styra något. Stäng av skrivskyddet under Inställningar.",
    settings: "Inställningar", set_features: "Funktioner", set_more: "Mer", read_only_d: "Blockerar alla skrivningar till hubben. Paneler och automationer kan fortfarande läsa allt.",
    set_configure: "Ändra inställningar", set_configure_d: "Adress, gardinriktning, kända apparater", report_problem_d: "Ett färdigt mejl till supporten", set_repairs: "Meddelanden och reparationer",
    set_repairs_d: "Sådant som behöver din uppmärksamhet", set_note: "När du slår på eller av skrivskydd laddas integrationen om en kort stund.",
    hub: "Hubb", host: "Adress", connection: "Anslutning", access_mode: "Åtkomst", version: "Programversion", spec_revision: "API-revision",
    hubkey: "HubKey giltig till", hubkey_label: "HubKey", token: "Molninloggning giltig till", days_left: "{0} dygn kvar", renewed: "förnyas automatiskt",
    appliances: "Kända apparater", invert: "Gardiner omvända", yes: "ja", no: "nej", connection_7d: "Anslutning, 7 dygn",
    devices: "Enheter", device: "Enhet", area: "Rum", status: "Status", battery: "Batteri", last_seen: "Senast sedd",
    reachable: "nåbar", unreachable: "ej nåbar", battery_low: "lågt", battery_ok: "OK",
    problems: "Behöver åtgärd", no_problems: "Allt är nåbart och inget batteri är lågt.", report_problem: "Rapportera ett problem",
    no_hub: "Ingen Cozify HUB hittades. Lägg till integrationen först.",
    opt_advanced: "Avancerat: flikarna Regler, Teknik och Diagnostik", opt_luxury: "Lyxkort (kräver button-card från Marketplace)",
    opt_entry_id: "Hubb", opt_language: "Språk (tomt: samma som Home Assistant)",
    strategy_desc: "Rum med lampor, brytare, klimat, gardiner och sensorer. Slå på Avancerat för regler, teknik och diagnostik.",
  },
  fi: {
    not_answering: "{0} ei vastaa", unnamed: "Nimetön laite", today: "tänään", active_now: "Päällä nyt", cloud_login: "Pilvikirjautuminen", from_meter: "sähkömittarista", now: "nyt", seen: "viimeksi", local: "paikallinen", cloud: "pilven kautta", full: "täysi ohjaus", ro_mode: "vain luku", lights_on_sub: "{0} / {1} päällä",
    home: "Koti", sensors: "Anturit", rules: "Säännöt", tech: "Tekniikka", diagnostics: "Diagnostiikka",
    other: "Muut", scenes: "Tilanteet", lights_on: "Valot", power_now: "Teho", offline: "Ei yhteyttä",
    all_ok: "kaikki tavoitettavissa", of_devices: "/ {0} laitetta", of_lights: "/ {0} valoa", sockets: "mittaavaa laitetta",
    on: "Päällä", off: "Pois", open: "Auki", closed: "Kiinni", opening: "Avautuu", closing: "Sulkeutuu",
    heating: "Lämmittää", cooling: "Jäähdyttää", idle: "Lepää", unavailable: "Ei saatavilla",
    no_controls: "Täällä ei ole ohjattavaa. Mittaukset ovat Anturit-välilehdellä.",
    no_sensors: "Antureita ei löytynyt.", no_rules: "Tässä keskittimessä ei ole sääntöjä.",
    rules_help: "Säännöt toimivat keskittimessä, myös kun Home Assistant ei ole käynnissä. Kun kytket säännön pois tästä, se kytkeytyy pois keskittimessä.",
    read_only: "Vain luku", read_only_note: "Keskitin on vain luku -tilassa: näkymä näyttää tilat mutta ei voi ohjata mitään. Kytke tila pois Asetukset-välilehdeltä.",
    settings: "Asetukset", set_features: "Toiminnot", set_more: "Lisää", read_only_d: "Estää kaiken kirjoittamisen keskittimeen. Näkymät ja automaatiot voivat edelleen lukea kaiken.",
    set_configure: "Muuta asetuksia", set_configure_d: "Osoite, verhojen suunta, tunnetut laitteet", report_problem_d: "Valmis viesti tukeen", set_repairs: "Ilmoitukset ja korjaukset",
    set_repairs_d: "Asiat, jotka tarvitsevat huomiotasi", set_note: "Kun vain luku -tila kytketään päälle tai pois, integraatio latautuu hetkeksi uudelleen.",
    hub: "Keskitin", host: "Osoite", connection: "Yhteys", access_mode: "Käyttö", version: "Laiteohjelmisto", spec_revision: "API-versio",
    hubkey: "HubKey voimassa", hubkey_label: "HubKey", token: "Pilvikirjautuminen voimassa", days_left: "{0} vrk jäljellä", renewed: "uusitaan automaattisesti",
    appliances: "Tunnetut laitteet", invert: "Verhot käänteisesti", yes: "kyllä", no: "ei", connection_7d: "Yhteys, 7 vrk",
    devices: "Laitteet", device: "Laite", area: "Huone", status: "Tila", battery: "Paristo", last_seen: "Viimeksi nähty",
    reachable: "tavoitettavissa", unreachable: "ei tavoitettavissa", battery_low: "heikko", battery_ok: "OK",
    problems: "Vaatii huomiota", no_problems: "Kaikki laitteet ovat tavoitettavissa eikä yksikään paristo ole heikko.", report_problem: "Ilmoita ongelmasta",
    no_hub: "Cozify HUB -keskitintä ei löytynyt. Lisää integraatio ensin.",
    opt_advanced: "Edistynyt: Säännöt-, Tekniikka- ja Diagnostiikka-välilehdet", opt_luxury: "Ylelliset kortit (vaatii button-cardin Marketplacesta)",
    opt_entry_id: "Keskitin", opt_language: "Kieli (tyhjä: sama kuin Home Assistantissa)",
    strategy_desc: "Huoneet valoineen, kytkimineen, ilmastoineen, verhoineen ja antureineen. Valitse Edistynyt nähdäksesi säännöt, tekniikan ja diagnostiikan.",
  },
};

const lang = (hass, forced) => {
  if (forced && STR[forced]) return forced;
  const l = ((hass && ((hass.locale && hass.locale.language) || hass.language)) || navigator.language || "en")
    .slice(0, 2).toLowerCase();
  return STR[l] ? l : "en";
};
const T = (l, key, ...args) => {
  let s = (STR[l] && STR[l][key]) || STR.en[key] || key;
  args.forEach((a, i) => { s = s.replace(`{${i}}`, a); });
  return s;
};
const dc = (l) => (l === "en" ? "." : ",");

// What an entity key means. Keys are the suffix of the unique id: <hub>_<device>_<key>.
const CONTROL_KEYS = ["light", "switch", "climate", "cover", "fan", "valve"];
const STATUS_KEYS = ["power", "target_temperature", "cover_position", "valve_opening", "ventilation_mode", "fan_speed", "aircon_mode"];
const BADGE_KEYS = ["temperature", "humidity", "co2"];
const MEASURE_KEYS = ["temperature", "humidity", "co2", "pressure", "lux", "active_power", "active_current", "energy_today",
  "heating_demand", "analog_value"];
const BINARY_KEYS = ["motion", "contact", "moisture", "smoke", "siren", "twilight"];
const ICONS = { temperature: "mdi:thermometer", humidity: "mdi:water-percent", co2: "mdi:molecule-co2",
  pressure: "mdi:gauge", lux: "mdi:brightness-5", active_power: "mdi:flash", energy_today: "mdi:lightning-bolt" };

// --- luxury building blocks (custom:button-card, styles inline) ----------------
const OFF_BG = "var(--ha-card-background, var(--card-background-color))";

// zones: [[upper limit, "r,g,b"], ...]; the last one is used above every limit
const zoneJs = (zones, valueJs) =>
  `const z=${JSON.stringify(zones)}; const v=(${valueJs}); let c=z[z.length-1][1]; ` +
  `if (v === null || Number.isNaN(v)) { c = '144,164,174'; } else { for (const [lim, rgb] of z) { if (v < lim) { c = rgb; break; } } } `;

function luxStat({ entity, name, icon, valueJs, textJs, subJs, zones, update }) {
  const z = zoneJs(zones, valueJs);
  return {
    type: "custom:button-card", entity, name, icon, show_state: false,
    triggers_update: update || [entity],
    tap_action: { action: "none" },
    custom_fields: { val: `[[[ return ${textJs}; ]]]`, sub: subJs ? `[[[ return ${subJs}; ]]]` : "" },
    styles: {
      card: [
        { padding: "12px 14px" }, { "border-radius": "20px" }, { height: "100%" }, { "min-height": "112px" },
        { background: `[[[ ${z} return 'linear-gradient(135deg, rgba(' + c + ',0.30) 0%, rgba(' + c + ',0.05) 100%)'; ]]]` },
        { border: `[[[ ${z} return '1px solid rgba(' + c + ',0.65)'; ]]]` },
        { "box-shadow": `[[[ ${z} return '0 0 18px rgba(' + c + ',0.35)'; ]]]` },
      ],
      grid: [{ "grid-template-areas": "\"i n\" \"val val\" \"sub sub\"" }, { "grid-template-columns": "26px 1fr" },
        { "grid-template-rows": "auto 1fr auto" }, { "column-gap": "6px" }],
      icon: [{ width: "22px" }, { color: `[[[ ${z} return 'rgb(' + c + ')'; ]]]` },
        { filter: `[[[ ${z} return 'drop-shadow(0 0 6px rgba(' + c + ',0.9))'; ]]]` }],
      name: [{ "justify-self": "start" }, { "text-align": "left" }, { "font-size": "13px" }, { "font-weight": "600" },
        { "line-height": "1.25" }, { "white-space": "normal" }, { overflow: "hidden" }, { display: "-webkit-box" },
        { "-webkit-line-clamp": "2" }, { "-webkit-box-orient": "vertical" }],
      custom_fields: {
        val: [{ "justify-self": "start" }, { "font-size": "24px" }, { "white-space": "nowrap" }, { "font-weight": "300" }, { "line-height": "1.1" },
          { color: `[[[ ${z} return 'rgb(' + c + ')'; ]]]` }],
        sub: [{ "justify-self": "start" }, { "font-size": "11px" }, { color: "var(--secondary-text-color)" }, { "white-space": "nowrap" }],
      },
    },
  };
}

// The settings look shared with Cozify HAN: a full-width glass card, a glowing icon in the colour of the
// function, a bold title and a small description. nameJs: a JavaScript expression for a title that follows a state.
function luxButton({ name, icon, rgb, tap_action, entity, nameJs, desc }) {
  const card = {
    type: "custom:button-card", name: nameJs ? `[[[ return ${nameJs}; ]]]` : name, icon, show_state: false, tap_action,
    hold_action: entity ? { action: "more-info" } : { action: "none" },
    styles: {
      card: [{ padding: "10px 14px" }, { "border-radius": "18px" }, { height: "100%" },
        { background: `linear-gradient(135deg, rgba(${rgb},0.28) 0%, rgba(${rgb},0.06) 100%)` },
        { border: `1px solid rgba(${rgb},0.6)` }, { "box-shadow": `0 0 14px rgba(${rgb},0.30)` }],
      grid: [{ "grid-template-areas": desc ? "\"i n\" \"i d\"" : "\"i n\"" }, { "grid-template-columns": "28px 1fr" }, { "column-gap": "8px" }],
      icon: [{ width: "22px" }, { color: `rgb(${rgb})` }, { filter: `drop-shadow(0 0 5px rgba(${rgb},0.9))` }],
      name: [{ "justify-self": "start" }, { "font-size": "14px" }, { "font-weight": "600" },
        { "white-space": "normal" }, { "text-align": "left" }, { "line-height": "1.2" }],
    },
  };
  if (desc) {
    card.custom_fields = { d: desc };
    card.styles.custom_fields = { d: [{ "justify-self": "start" }, { "font-size": "11px" }, { opacity: "0.65" }, { "text-align": "left" },
      { "line-height": "1.25" }, { "margin-top": "2px" }] };
  }
  if (entity) card.entity = entity;
  return card;
}

// The Diagnostics view's one way to report a problem: the integration page, where Configure > Report a problem
// prepares a finished mail to support. Only offered while the integration has the feature switched on.
const REPORT_PATH = `/config/integrations/integration/${DOMAIN}`;
const reportAction = { action: "navigate", navigation_path: REPORT_PATH };

// A device tile that glows while active. rgbJs / onJs / stJs / infoJs are JavaScript
// expressions evaluated by button-card with `entity` in scope.
function luxTile({ entity, name, rgbJs, onJs, stJs, infoJs, infoText, tap, compact }) {
  const on = `(entity && (${onJs}))`;
  const z = compact
    ? { pad: "10px 10px 9px", minH: "84px", icon: "22px", col: "24px", name: "12px", st: "15px", st_w: "500" }
    : { pad: "12px 14px", minH: "96px", icon: "26px", col: "30px", name: "13px", st: "22px", st_w: "300" };
  return {
    type: "custom:button-card", entity, name, show_state: false, triggers_update: [entity],
    tap_action: tap || { action: "more-info" }, hold_action: { action: "more-info" },
    custom_fields: {
      st: `[[[ if (!entity) return '–'; return ${stJs}; ]]]`,
      info: infoText && !compact ? `[[[ return ${JSON.stringify(infoText)}; ]]]`
        : infoJs && !compact ? `[[[ if (!entity) return ''; return ${infoJs}; ]]]` : "",
    },
    styles: {
      card: [{ padding: z.pad }, { "border-radius": "18px" }, { height: "100%" }, { "min-height": z.minH },
        { transition: "all 0.35s ease" },
        { background: `[[[ if (!${on}) return '${OFF_BG}'; const c = ${rgbJs}; return 'linear-gradient(135deg, rgba(' + c + ',0.32) 0%, rgba(' + c + ',0.08) 100%)'; ]]]` },
        { border: `[[[ if (!${on}) return '1px solid rgba(255,255,255,0.06)'; return '1px solid rgba(' + (${rgbJs}) + ',0.75)'; ]]]` },
        { "box-shadow": `[[[ if (!${on}) return 'none'; return '0 0 18px rgba(' + (${rgbJs}) + ',0.40)'; ]]]` }],
      grid: compact
        ? [{ "grid-template-areas": "\"i\" \"n\" \"st\"" }, { "grid-template-columns": "1fr" },
          { "grid-template-rows": "auto 1fr auto" }, { "row-gap": "4px" }]
        : [{ "grid-template-areas": "\"i n\" \"st st\" \"info info\"" }, { "grid-template-columns": "30px 1fr" },
          { "grid-template-rows": "auto 1fr auto" }, { "column-gap": "8px" }],
      img_cell: compact ? [{ "justify-self": "start" }, { width: z.col }, { height: z.col }] : [],
      icon: [{ width: z.icon },
        { color: `[[[ return ${on} ? 'rgb(' + (${rgbJs}) + ')' : 'var(--secondary-text-color)'; ]]]` },
        { filter: `[[[ return ${on} ? 'drop-shadow(0 0 6px rgba(' + (${rgbJs}) + ',0.9))' : 'none'; ]]]` }],
      name: [{ "justify-self": "start" }, { "align-self": "start" }, { "text-align": "left" }, { "font-size": z.name },
        { "font-weight": "600" }, { "line-height": "1.25" }, { "white-space": "normal" }, { overflow: "hidden" },
        { display: "-webkit-box" }, { "-webkit-line-clamp": "2" }, { "-webkit-box-orient": "vertical" }, { "max-width": "100%" }],
      custom_fields: {
        st: [{ "justify-self": "start" }, { "font-size": z.st }, { "font-weight": z.st_w }, { "line-height": "1.2" },
          { "margin-top": compact ? "0" : "4px" }, { "white-space": "nowrap" }, { overflow: "hidden" }, { "text-overflow": "ellipsis" },
          { "max-width": "100%" },
          { color: `[[[ return ${on} ? 'rgb(' + (${rgbJs}) + ')' : 'var(--primary-text-color)'; ]]]` }],
        info: [{ "justify-self": "start" }, { "font-size": "12px" }, { color: "var(--secondary-text-color)" }, { "white-space": "nowrap" },
          { overflow: "hidden" }, { "text-overflow": "ellipsis" }, { "max-width": "100%" }],
      },
    },
    extra_styles: "ha-card:active { transform: scale(0.97); }",
  };
}

const words = (l) => JSON.stringify(Object.fromEntries(
  ["on", "off", "open", "closed", "opening", "closing", "heating", "cooling", "idle", "unavailable"].map((k) => [k, T(l, k)])));

function controlTile(key, entity, name, l, readOnly) {
  const card = controlTileFull(key, entity, name, l, readOnly);
  return card;
}

function controlTileFull(key, entity, name, l, readOnly) {
  const w = `(${words(l)})`;
  const toggle = readOnly ? { action: "more-info" } : { action: "toggle" };
  const num = (expr, digits) => `(Number(${expr}).toFixed(${digits}).replace('.', '${dc(l)}'))`;
  const unavailable = `entity.state === 'unavailable' ? ${w}.unavailable : `;
  switch (key) {
    case "light":
      return luxTile({ compact: true, entity, name, tap: toggle, rgbJs: "'255,179,0'", onJs: "entity.state === 'on'",
        stJs: `${unavailable}(entity.state !== 'on' ? ${w}.off : (entity.attributes.brightness != null ? Math.round(entity.attributes.brightness / 2.55) + ' %' : ${w}.on))` });
    case "switch":
    case "power":
      return luxTile({ compact: true, entity, name, tap: key === "power" ? { action: "more-info" } : toggle, rgbJs: "'77,182,172'",
        onJs: "entity.state === 'on'", stJs: `${unavailable}(entity.state === 'on' ? ${w}.on : ${w}.off)` });
    case "climate":
      return luxTile({ compact: true, entity, name,
        rgbJs: "(entity.attributes.hvac_action === 'cooling' || entity.state === 'cool') ? '79,195,247' : '255,112,67'",
        onJs: "['heating', 'cooling'].includes(entity.attributes.hvac_action) || (entity.attributes.hvac_action == null && entity.state !== 'off')",
        stJs: `${unavailable}(entity.state === 'off' ? ${w}.off : ` +
          `(entity.attributes.current_temperature != null ? ${num("entity.attributes.current_temperature", 1)} + '°' : '') + ` +
          `(entity.attributes.temperature != null ? ' → ' + ${num("entity.attributes.temperature", 1)} + '°' : ''))` });
    case "cover":
      return luxTile({ compact: true, entity, name, tap: toggle, rgbJs: "'100,181,246'", onJs: "entity.state !== 'closed'",
        stJs: `${unavailable}(entity.attributes.current_position != null ? entity.attributes.current_position + ' %' : (${w}[entity.state] || entity.state))`,
        infoJs: `entity.state === 'opening' || entity.state === 'closing' ? ${w}[entity.state] : ''` });
    case "fan": {
      // the preset (home, away, boost ...) as Home Assistant translates it
      const presetJs = "(entity.attributes.preset_mode ? (hass.formatEntityAttributeValue ? " +
        "hass.formatEntityAttributeValue(entity, 'preset_mode') : entity.attributes.preset_mode) : '')";
      return luxTile({ compact: true, entity, name, tap: toggle, rgbJs: "'0,188,212'", onJs: "entity.state === 'on'",
        stJs: `${unavailable}(entity.state !== 'on' ? ${w}.off : (${presetJs} || (entity.attributes.percentage != null ? entity.attributes.percentage + ' %' : ${w}.on)))`,
        infoJs: "entity.state === 'on' && entity.attributes.preset_mode && entity.attributes.percentage != null ? entity.attributes.percentage + ' %' : ''" });
    }
    case "valve":
      return luxTile({ compact: true, entity, name, rgbJs: "'41,182,246'", onJs: "entity.state !== 'closed'",
        stJs: `${unavailable}(entity.attributes.current_position != null ? entity.attributes.current_position + ' %' : (${w}[entity.state] || entity.state))` });
    default: // read-only mirrors: show the value
      // numbers keep their unit; words (the enum sensors: ventilation mode, fan mode, mode) are shown
      // the way Home Assistant translates them, not as the raw state value
      return luxTile({ compact: true, entity, name, rgbJs: "'144,164,174'", onJs: "!['off', 'closed', '0', 'stopped', 'unavailable', 'unknown'].includes(entity.state)",
        stJs: "(isNaN(parseFloat(entity.state)) && hass.formatEntityState ? hass.formatEntityState(entity) : " +
          "(entity.state + (entity.attributes.unit_of_measurement ? ' ' + entity.attributes.unit_of_measurement : '')))" });
  }
}

function plainControl(key, entity, name) {
  const features = { light: [{ type: "light-brightness" }], cover: [{ type: "cover-open-close" }],
    climate: [{ type: "target-temperature" }], fan: [{ type: "fan-speed" }], valve: [{ type: "valve-open-close" }] }[key];
  return { type: "tile", entity, name, ...(features ? { features, features_position: "bottom" } : {}) };
}

const SENSOR_ZONES = {
  temperature: [[18, "79,195,247"], [24, "102,187,106"], [1e12, "255,112,67"]],
  humidity: [[30, "255,179,0"], [60, "102,187,106"], [1e12, "79,195,247"]],
  co2: [[800, "102,187,106"], [1200, "255,179,0"], [1e12, "239,83,80"]],
  active_power: [[100, "144,164,174"], [1500, "102,187,106"], [1e12, "255,179,0"]],
};
const BINARY_RGB = { motion: "255,179,0", contact: "100,181,246", moisture: "239,83,80", smoke: "239,83,80", siren: "239,83,80", twilight: "126,87,194" };

function sensorTile(key, entity, name, l) {
  if (BINARY_KEYS.includes(key)) {
    return luxTile({ entity, name, rgbJs: `'${BINARY_RGB[key] || "77,182,172"}'`, onJs: "entity.state === 'on'",
      stJs: "(hass.formatEntityState ? hass.formatEntityState(entity) : entity.state)",
      infoJs: "(entity.last_changed ? new Date(entity.last_changed).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'}) : '')" });
  }
  const zones = SENSOR_ZONES[key] || [[1e12, "77,182,172"]];
  const digits = ["temperature", "pressure"].includes(key) ? 1 : 0;
  return luxStat({ entity, name, icon: ICONS[key],
    valueJs: "parseFloat(entity.state) || 0",
    textJs: `(isNaN(parseFloat(entity.state)) ? '–' : parseFloat(entity.state).toFixed(${digits}).replace('.', '${dc(l)}')) + ' ' + (entity.attributes.unit_of_measurement || '')`,
    zones });
}

// Hub scenes and rules are named "<hub title> <name>" / "<hub title> Rule: <name>".
function shortName(hass, id, h) {
  let n = ((hass.states[id] || {}).attributes || {}).friendly_name || id;
  if (h && h.title && n.startsWith(h.title)) n = n.slice(h.title.length);
  n = n.replace(/^[\s,:-]+/, "").replace(/^(Rule|Regel|Sääntö):\s*/i, "");
  return n || id;
}

const html = (x) => String(x).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

// --- views -------------------------------------------------------------------
const heading = (text, icon, badges) => ({ type: "heading", heading: text, icon, ...(badges && badges.length ? { badges } : {}) });
const grid = (cards, columns = 2) => ({ type: "grid", columns, square: false, cards });
const full = (card) => ({ ...card, grid_options: { columns: "full", rows: "auto" } });
const AREA_ICON = "mdi:sofa-outline";

function byArea(devices, l) {
  const out = new Map();
  for (const d of devices) {
    const a = d.area || T(l, "other");
    if (!out.has(a)) out.set(a, []);
    out.get(a).push(d);
  }
  return out;
}
const areaIcon = (devices) => (devices.find((d) => d.area_icon) || {}).area_icon || AREA_ICON;

function controlsOf(d, readOnly) {
  const keys = readOnly ? STATUS_KEYS : CONTROL_KEYS;
  return keys.filter((k) => d.entities[k]).map((k) => [k, d.entities[k]]);
}

const COLD_STORAGE = /kylsk|\bkyl\b|frys|jääkaap|pakasti|fridge|freezer/i;
const BIG_CONSUMER_W = 100; // a device drawing more than this is shown as "active now"
const CHIP = (rgb) => `display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:999px;` +
  `font-size:13px;font-weight:600;white-space:nowrap;background:linear-gradient(135deg,rgba(${rgb},0.30),rgba(${rgb},0.08));` +
  `border:1px solid rgba(${rgb},0.7);box-shadow:0 0 12px rgba(${rgb},0.35);color:var(--primary-text-color)`;
const hasControl = (d) => ["switch", "light", "power", "climate"].some((k) => d.entities[k]);

// The very top of Home: a flame and the name of every large consumer that is on (no watts) and, when
// devices stop answering, one small red chip that opens Diagnostics. Each card disappears when empty.
const chipHtml = (rgb, icon, textJs) => `'<span style="${CHIP(rgb)}"><ha-icon icon="${icon}" style="--mdc-icon-size:16px;color:rgb(${rgb})"></ha-icon>' + ${textJs} + '</span>'`;
function chipCard({ update, htmlJs, tap }) {
  return {
    type: "custom:button-card", entity: update[0], triggers_update: update, show_name: false, show_icon: false,
    show_state: false, tap_action: tap || { action: "none" }, hold_action: { action: "none" },
    custom_fields: { chips: `[[[ ${htmlJs} ]]]` },
    styles: {
      card: [{ background: "none" }, { border: "none" }, { "box-shadow": "none" }, { padding: "0" }, { overflow: "visible" },
        { display: `[[[ ${htmlJs.replace(/return /g, "const __r = ")}; return __r ? 'block' : 'none'; ]]]` }],
      grid: [{ "grid-template-areas": "\"chips\"" }],
      custom_fields: { chips: [{ "justify-self": "start" }] },
    },
    grid_options: { columns: "full", rows: "auto" },
  };
}

function statusCards(h, l, diagnosticsPath) {
  const esc = html;
  const consumers = h.devices.filter((d) => d.entities.active_power && hasControl(d))
    .map((d) => ({ n: esc(d.name), p: d.entities.active_power }));
  const heaters = h.devices.filter((d) => d.entities.climate).map((d) => ({ n: esc(d.name), c: d.entities.climate }));
  const appliances = h.devices.filter((d) => d.entities.appliance_running).map((d) => ({ n: esc(d.name), a: d.entities.appliance_running }));
  const reach = h.devices.map((d) => d.entities.reachable).filter(Boolean);
  const cards = [];
  const active = [...consumers.map((x) => x.p), ...heaters.map((x) => x.c), ...appliances.map((x) => x.a)];
  if (active.length) {
    cards.push(chipCard({ update: active, htmlJs: `
      const C = ${JSON.stringify(consumers)}, H = ${JSON.stringify(heaters)}, A = ${JSON.stringify(appliances)};
      const on = [];
      for (const x of C) { if (parseFloat((states[x.p] || {}).state) > ${BIG_CONSUMER_W}) on.push(x.n); }
      for (const x of H) { if (((states[x.c] || {}).attributes || {}).hvac_action === 'heating' && !on.includes(x.n)) on.push(x.n); }
      for (const x of A) { if ((states[x.a] || {}).state === 'on' && !on.includes(x.n)) on.push(x.n); }
      return on.length ? '<div style="display:flex;flex-wrap:wrap;gap:8px">' + on.map((n) => ${chipHtml("255,112,67", "mdi:fire", "n")}).join('') + '</div>' : '';` }));
  }
  if (reach.length) {
    cards.push(chipCard({ update: reach, tap: { action: "navigate", navigation_path: diagnosticsPath }, htmlJs: `
      const n = ${JSON.stringify(reach)}.filter((id) => (states[id] || {}).state === 'off').length;
      return n ? ${chipHtml("239,83,80", "mdi:lan-disconnect", `'${T(l, "not_answering")}'.replace('{0}', n) + ' ›'`)} : '';` }));
  }
  return cards;
}

// Section cards placed on the 12-column section grid: 4 = three per row on a phone.
const sized = (card, columns) => ({ ...card, grid_options: { columns, rows: "auto" } });
// hidden while the entity does not answer (unavailable) or has no value yet (unknown)
const whenAnswers = (card, entity) => ({ ...card, visibility: [{ condition: "and", conditions: [
  { condition: "state", entity, state_not: "unavailable" }, { condition: "state", entity, state_not: "unknown" }] }] });
const whenAvailable = (card, entity) => ({ ...card, visibility: [{ condition: "state", entity, state_not: "unavailable" }] });

function homeView(h, l, lux, hass) {
  const sections = [];
  const top = [];
  if (h.read_only) top.push(full({ type: "markdown", content: `**${T(l, "read_only")}.** ${T(l, "read_only_note")}` }));
  if (lux) {
    top.push(...statusCards(h, l, "diagnostik"));
    const hero = [];
    const lights = h.devices.map((d) => d.entities.light).filter(Boolean);
    // the electricity meter (a device that measures power but controls nothing) is the whole home;
    // without one, the metering sockets are summed
    const meters = h.devices.filter((d) => d.entities.active_power && !hasControl(d)).map((d) => d.entities.active_power);
    const power = meters.length ? meters : h.devices.map((d) => d.entities.active_power).filter(Boolean);
    if (lights.length) {
      const n = `${JSON.stringify(lights)}.filter(id => (states[id] || {}).state === 'on').length`;
      hero.push(luxStat({ entity: lights[0], name: T(l, "lights_on"), icon: "mdi:lightbulb-group", update: lights,
        valueJs: n, textJs: `${n}`, subJs: `'${T(l, "of_lights", lights.length)}'`,
        zones: [[1, "144,164,174"], [1e12, "255,179,0"]] }));
    }
    if (power.length) {
      const w = `${JSON.stringify(power)}.reduce((s, id) => s + (parseFloat((states[id] || {}).state) || 0), 0)`;
      hero.push(luxStat({ entity: power[0], name: T(l, "power_now"), icon: "mdi:flash", update: power,
        valueJs: w, textJs: `(${w} >= 1000 ? (${w} / 1000).toFixed(2).replace('.', '${dc(l)}') + ' kW' : Math.round(${w}) + ' W')`,
        subJs: meters.length ? `'${T(l, "from_meter")}'` : `'${power.length} ${T(l, "sockets")}'`,
        zones: [[1500, "102,187,106"], [5000, "255,179,0"], [1e12, "239,83,80"]] }));
    }
    hero.forEach((c) => top.push(sized(c, 6)));
  }
  if (h.scenes.length) {
    top.push(heading(T(l, "scenes"), "mdi:palette"));
    const run = (id) => ({ action: "perform-action", perform_action: "scene.turn_on", target: { entity_id: id } });
    h.scenes.forEach((id) => top.push(sized(lux
      ? luxButton({ name: shortName(hass, id, h), icon: "mdi:palette", rgb: "171,71,188", tap_action: run(id), entity: id })
      : { type: "tile", entity: id, name: shortName(hass, id, h), tap_action: run(id), hide_state: true }, 6)));
  }
  if (top.length) sections.push({ type: "grid", cards: top, column_span: 2 });

  for (const [area, devices] of byArea(h.devices, l)) {
    const controls = devices.flatMap((d) => controlsOf(d, h.read_only).map(([k, id]) => [k, id, d.name]));
    if (!controls.length) continue;
    // a fridge or freezer must not stand in for the room's temperature
    const badges = BADGE_KEYS.flatMap((k) => {
      const id = devices.filter((d) => !COLD_STORAGE.test(d.name)).map((d) => d.entities[k]).find(Boolean);
      return id ? [{ type: "entity", entity: id, show_state: true, show_icon: true,
        visibility: [{ condition: "state", entity: id, state_not: "unavailable" }] }] : [];
    });
    // devices that do not answer are left out here (they are listed under Diagnostics);
    // a room where nothing answers disappears
    sections.push({
      type: "grid",
      visibility: [{ condition: "or", conditions: controls.map(([, id]) => ({ condition: "state", entity: id, state_not: "unavailable" })) }],
      cards: [heading(area, areaIcon(devices), badges),
        ...controls.map(([k, id, name]) => whenAvailable(
          lux ? sized(controlTile(k, id, name, l, h.read_only), 4) : sized(plainControl(k, id, name), 6), id))],
    });
  }
  return { title: T(l, "home"), path: "hem", icon: "mdi:home", type: "sections", max_columns: 3, sections };
}

const PRIMARY = ["temperature", "active_power", "co2", "humidity", "lux", "pressure", "analog_value", "heating_demand",
  "active_current", "energy_today"];

// One tile per device: the main measurement large, the others on the line below.
function deviceSensorTile(d, keys, l) {
  const primary = PRIMARY.find((k) => keys.includes(k)) || keys[0];
  const rest = keys.filter((k) => k !== primary);
  const ids = [primary, ...rest].map((k) => d.entities[k]);
  // value with unit; watts from 1000 up as kW; '' when the value is missing (left out of the line below)
  const fmt = (id, digits, dash) => `(() => { const s = states['${id}']; let v = s ? parseFloat(s.state) : NaN; ` +
    `let u = s ? (s.attributes.unit_of_measurement || '') : ''; let d = ${digits}; ` +
    `if (Number.isNaN(v)) return '${dash ? "–" : ""}'; if (u === 'W' && Math.abs(v) >= 1000) { v = v / 1000; u = 'kW'; d = 2; } ` +
    `if (u === 'Pa') { v = v / 100; u = 'hPa'; } if (u === 'hPa') d = 0; ` +
    `return v.toFixed(d).replace('.', '${dc(l)}') + (u ? ' ' + u : ''); })()`;
  const digits = (k) => (["temperature", "pressure"].includes(k) ? 1 : 0);
  return luxStat({
    entity: d.entities[primary], name: d.name, icon: ICONS[primary], update: ids,
    valueJs: "parseFloat(entity.state)",
    textJs: fmt(d.entities[primary], digits(primary), true),
    subJs: rest.length ? `[${rest.map((k) => {
      const f = fmt(d.entities[k], digits(k), false);
      return k === "energy_today" ? `((x) => (x ? x + ' ${T(l, "today")}' : ''))(${f})` : f;
    }).join(", ")}].filter(Boolean).join(' · ')` : null,
    zones: SENSOR_ZONES[primary] || [[1e12, "77,182,172"]],
  });
}

function sensorsView(h, l, lux) {
  const sections = [];
  for (const [area, devices] of byArea(h.devices, l)) {
    // [card, main entity]: a tile whose device does not answer is hidden, and a room with nothing left disappears
    const tiles = devices.flatMap((d) => {
      const measures = MEASURE_KEYS.filter((k) => d.entities[k]);
      const binaries = BINARY_KEYS.filter((k) => d.entities[k]);
      if (!lux) return [...measures, ...binaries].map((k) => [{ type: "tile", entity: d.entities[k], name: d.name }, d.entities[k]]);
      const primary = PRIMARY.find((k) => measures.includes(k)) || measures[0];
      return [...(measures.length ? [[deviceSensorTile(d, measures, l), d.entities[primary]]] : []),
        ...binaries.map((k) => [sensorTile(k, d.entities[k], d.name, l), d.entities[k]])];
    });
    if (!tiles.length) continue;
    sections.push({ type: "grid",
      visibility: [{ condition: "or", conditions: tiles.map(([, id]) => ({ condition: "state", entity: id, state_not: "unavailable" })) }],
      cards: [heading(area, areaIcon(devices)), grid(tiles.map(([c, id]) => whenAnswers(c, id)), 2)] });
  }
  if (!sections.length) sections.push({ type: "grid", cards: [{ type: "markdown", content: T(l, "no_sensors") }] });
  return { title: T(l, "sensors"), path: "sensorer", icon: "mdi:thermometer", type: "sections", max_columns: 3, sections };
}

function rulesView(h, l, lux, hass) {
  const cards = [heading(T(l, "rules"), "mdi:robot"), { type: "markdown", content: T(l, "rules_help") }];
  if (!h.rules.length) {
    cards.push({ type: "markdown", content: T(l, "no_rules") });
  } else if (lux) {
    const w = `(${words(l)})`;
    // the devices a rule reads from and acts on, so that rules with the same name can be told apart
    const names = new Map(h.devices.filter((d) => d.id).map((d) => [d.id, d.name]));
    const devicesOf = (id) => {
      const a = ((hass.states[id] || {}).attributes) || {};
      const found = [];
      for (const part of [a.inputs, a.outputs]) {
        for (const list of Object.values(part && typeof part === "object" ? part : {})) {
          for (const dev of Array.isArray(list) ? list : []) {
            const n = names.get(dev);
            if (n && !found.includes(n)) found.push(n);
          }
        }
      }
      return found.length ? html(found.slice(0, 2).join(", ") + (found.length > 2 ? ` +${found.length - 2}` : "")) : "";
    };
    const tiles = h.rules.map((id) => luxTile({ entity: id, name: shortName(hass, id, h), infoText: devicesOf(id),
      tap: id.startsWith("switch.") ? { action: "toggle" } : { action: "more-info" },
      rgbJs: "'171,71,188'", onJs: "entity.state === 'on'",
      stJs: `entity.state === 'unavailable' ? ${w}.unavailable : (entity.state === 'on' ? ${w}.on : ${w}.off)` }));
    cards.push(grid(tiles, 2));
  } else {
    cards.push({ type: "entities", show_header_toggle: false, state_color: true,
      entities: h.rules.map((id) => ({ entity: id, name: shortName(hass, id, h) })) });
  }
  return { title: T(l, "rules"), path: "regler", icon: "mdi:robot", type: "sections", max_columns: 2,
    sections: [{ type: "grid", cards }] };
}

// --- glass panels for the technical tabs ---------------------------------------------
// A button-card that renders an HTML list computed from the live states. rgbJs decides the
// colour of the glowing edge (red while something needs attention, green when all is well).
function luxPanel({ entity, update, htmlJs, rgbJs }) {
  return {
    type: "custom:button-card", entity, triggers_update: update, show_name: false, show_icon: false, show_state: false,
    tap_action: { action: "none" }, hold_action: { action: "none" },
    custom_fields: { body: `[[[ ${htmlJs} ]]]` },
    styles: {
      card: [{ padding: "14px 16px" }, { "border-radius": "20px" },
        { background: `[[[ const c = ${rgbJs}; return 'linear-gradient(135deg, rgba(' + c + ',0.16) 0%, rgba(' + c + ',0.03) 100%)'; ]]]` },
        { border: `[[[ return '1px solid rgba(' + (${rgbJs}) + ',0.55)'; ]]]` },
        { "box-shadow": `[[[ return '0 0 18px rgba(' + (${rgbJs}) + ',0.25)'; ]]]` }],
      grid: [{ "grid-template-areas": "\"body\"" }],
      custom_fields: { body: [{ "justify-self": "stretch" }, { "text-align": "left" }, { "font-size": "14px" }, { "line-height": "1.45" },
        { "white-space": "normal" }, { "overflow-wrap": "break-word" }, { "min-width": "0" }] },
    },
  };
}
// JS helpers available inside the panels' templates
const PANEL_JS = `const dot = (rgb) => '<span style="display:inline-block;width:9px;height:9px;border-radius:50%;flex:none;' +
    'background:rgb(' + rgb + ');box-shadow:0 0 6px rgba(' + rgb + ',0.9);margin-top:6px"></span>';
  const row = (rgb, html) => '<div style="display:flex;gap:10px;align-items:flex-start;padding:3px 0">' + dot(rgb) + '<div>' + html + '</div></div>';
  const muted = (t) => '<span style="color:var(--secondary-text-color)">' + t + '</span>';
  const when = (iso) => { const d = new Date(iso); const p = (n) => String(n).padStart(2, '0');
    return d.getDate() + '.' + (d.getMonth() + 1) + '. ' + p(d.getHours()) + ':' + p(d.getMinutes()); };
  const GREEN = '102,187,106', RED = '239,83,80', AMBER = '255,179,0', GREY = '144,164,174';`;

function techView(h, l, lux) {
  if (lux) return luxTechView(h, l);
  const date = (ts) => `{{ (${ts} | timestamp_custom('%-d.%-m.%Y')) }} · ${T(l, "days_left", `{{ ((${ts} - as_timestamp(now())) / 86400) | round(0) | int }}`)}`;
  const tr = (id, map) => `{% set m = ${JSON.stringify(map)} %}{% set v = states('${id}') %}{{ m[v] if v in m else v }}`;
  const rows = [[T(l, "host"), h.host || "–"]];
  if (h.hub.connection) rows.push([T(l, "connection"), tr(h.hub.connection, { local: T(l, "local"), cloud: T(l, "cloud") })]);
  if (h.hub.access_mode) rows.push([T(l, "access_mode"), tr(h.hub.access_mode, { full: T(l, "full"), read_only: T(l, "ro_mode") })]);
  const version = h.version || (h.hub.version ? `{{ states('${h.hub.version}') }}` : null);
  if (version) rows.push([T(l, "version"), version]);
  if (h.hub.spec_revision) rows.push([T(l, "spec_revision"), `{{ states('${h.hub.spec_revision}') }}`]);
  if (h.hub_key_expires) rows.push([T(l, "hubkey"), `${date(h.hub_key_expires)}<br><sub>${T(l, "renewed")}</sub>`]);
  if (h.cloud_token_expires) rows.push([T(l, "token"), `${date(h.cloud_token_expires)}<br><sub>${T(l, "renewed")}</sub>`]);
  rows.push([T(l, "devices"), String(h.devices.length)]);
  if (h.appliances) rows.push([T(l, "appliances"), String(h.appliances)]);
  if (h.invert_covers || h.devices.some((d) => d.entities.cover)) rows.push([T(l, "invert"), T(l, h.invert_covers ? "yes" : "no")]);
  const left = [heading(h.title, "mdi:router-wireless"),
    { type: "markdown", content: `| ${T(l, "hub")} | |\n|---|---|\n` + rows.map(([a, b]) => `| ${a} | ${b} |`).join("\n") }];
  const sections = [{ type: "grid", cards: left }];
  // no title on the graph itself: it renders twice the size of the other headings
  if (h.hub.connection) sections.push({ type: "grid", cards: [heading(T(l, "connection_7d"), "mdi:lan-connect"),
    { type: "history-graph", hours_to_show: 168, entities: [{ entity: h.hub.connection, name: T(l, "connection") }] }] });
  return { title: T(l, "tech"), path: "teknik", icon: "mdi:cog", type: "sections", max_columns: 2, sections };
}

// A compact list rather than a table: the lines wrap on a phone and need no horizontal scrolling.
function diagnosticsView(h, l, lux, problemReport) {
  if (lux) return luxDiagnosticsView(h, l, problemReport);
  const devs = h.devices.filter((d) => d.entities.reachable || d.entities.battery_low);
  const esc = (s) => String(s).replace(/[|*_`]/g, " ").replace(/'/g, "’");
  // when the hub last heard from a device that stopped answering
  const seen = (d) => (d.entities.reachable
    ? `{% set t = state_attr('${d.entities.reachable}', 'last_seen') %}{{ ' · ${T(l, "seen")}\u00a0' ~ (t | as_datetime | as_local).strftime('%-d.%-m.\u00a0%H:%M') if t else '' }}`
    : "");
  const offline = (d) => (d.entities.reachable ? `is_state('${d.entities.reachable}', 'off')` : "false");
  const low = (d) => (d.entities.battery_low ? `is_state('${d.entities.battery_low}', 'on')` : "false");
  const area = (d) => esc(d.area || T(l, "other"));

  const problems = devs.map((d) =>
    `{% if ${offline(d)} %}❌ **${esc(d.name)}** · ${area(d)}${seen(d)}  \n{% endif %}` +
    `{% if ${low(d)} %}🪫 **${esc(d.name)}** · ${area(d)} · ${T(l, "battery")} ${T(l, "battery_low")}  \n{% endif %}`).join("");
  const attention = { type: "markdown", content:
    `{% set p %}${problems}{% endset %}{{ p if p | trim else '✅ ${T(l, "no_problems")}' }}` };

  const groups = [...byArea(devs, l)].map(([a, list]) => `**${esc(a)}**  \n` + list.map((d) =>
    `{{ '❌' if ${offline(d)} else '✅' }} ${esc(d.name)}{{ ' 🪫' if ${low(d)} else '' }}`).join("  \n"));
  const list = { type: "markdown", content: groups.join("\n\n") };
  return { title: T(l, "diagnostics"), path: "diagnostik", icon: "mdi:stethoscope", type: "sections", max_columns: 2,
    sections: [
      { type: "grid", cards: [heading(T(l, "problems"), "mdi:alert-circle-outline"), attention,
        ...(problemReport ? [{ type: "button", name: T(l, "report_problem"), icon: "mdi:email-alert-outline",
          show_state: false, tap_action: reportAction }] : [])] },
      { type: "grid", cards: [heading(T(l, "devices"), "mdi:format-list-bulleted"), list] }] };
}

// The Settings view: the look of the settings of Cozify HAN (see docs/UI_STANDARD.md). Always shown, also without
// the advanced tabs. The read-only switch lives here and nowhere else.
function settingsView(h, l, lux, problemReport) {
  const open = (path) => ({ action: "navigate", navigation_path: path });
  const integration = `/config/integrations/integration/${DOMAIN}`;
  const on = T(l, "on"), off = T(l, "off");
  const switches = h.hub.read_only ? [lux
    ? luxButton({ entity: h.hub.read_only, icon: "mdi:lock-outline", rgb: "100,181,246", desc: T(l, "read_only_d"),
      nameJs: `${JSON.stringify(T(l, "read_only") + ": ")} + (entity.state === 'on' ? '${on}' : '${off}')`, tap_action: { action: "toggle" } })
    : { type: "button", entity: h.hub.read_only, name: T(l, "read_only"), icon: "mdi:lock-outline", show_state: true,
      tap_action: { action: "toggle" } }] : [];
  const link = (name, desc, icon, rgb, path) => (lux ? luxButton({ name, desc, icon, rgb, tap_action: open(path) })
    : { type: "button", name, icon, tap_action: open(path) });
  const cards = [
    ...(switches.length ? [heading(T(l, "set_features"), "mdi:toggle-switch-outline"), ...switches] : []),
    heading(T(l, "set_more"), "mdi:cog-outline"),
    link(T(l, "set_configure"), T(l, "set_configure_d"), "mdi:cog", "255,202,40", integration),
    ...(problemReport ? [link(T(l, "report_problem"), T(l, "report_problem_d"), "mdi:email-fast-outline", "129,199,132", integration)] : []),
    link(T(l, "set_repairs"), T(l, "set_repairs_d"), "mdi:wrench-outline", "239,154,154", "/config/repairs"),
    full({ type: "markdown", text_only: true, content: `<font color="gray">${T(l, "set_note")}</font>` })];
  return { title: T(l, "settings"), path: "installningar", icon: "mdi:cog-outline", type: "sections", max_columns: 2,
    sections: [{ type: "grid", cards }] };
}

function luxTechView(h, l) {
  const H = {
    host: h.host || "–", version: h.version, hubkey: h.hub_key_expires, token: h.cloud_token_expires,
    devices: h.devices.length, appliances: h.appliances, invert: h.invert_covers,
    covers: h.devices.some((d) => d.entities.cover), conn: h.hub.connection, access: h.hub.access_mode,
    ver: h.hub.version, spec: h.hub.spec_revision,
  };
  const L = Object.fromEntries(["host", "connection", "access_mode", "version", "spec_revision", "hubkey", "token", "devices",
    "appliances", "invert", "local", "cloud", "full", "ro_mode", "days_left", "renewed", "yes", "no", "cloud_login", "hubkey_label"].map((k) => [k, T(l, k)]));
  const update = [H.conn, H.access, H.ver, H.spec].filter(Boolean);
  const html = `${PANEL_JS}
    const H = ${JSON.stringify(H)}, L = ${JSON.stringify(L)};
    const st = (id) => (id && states[id] ? states[id].state : null);
    const line = (rgb, label, value) => '<div style="display:flex;gap:10px;align-items:flex-start;padding:4px 0;' +
      'border-bottom:1px solid rgba(255,255,255,0.06)">' + dot(rgb) +
      '<div style="flex:1;color:var(--secondary-text-color)">' + label + '</div><div style="text-align:right">' + value + '</div></div>';
    const exp = (ts) => { const days = Math.round((ts * 1000 - Date.now()) / 86400000); const d = new Date(ts * 1000);
      return [days > 7 ? GREEN : days > 2 ? AMBER : RED,
        d.getDate() + '.' + (d.getMonth() + 1) + '.' + d.getFullYear() + '<br>' + muted(L.days_left.replace('{0}', days)) + '<br>' + muted(L.renewed)]; };
    let out = line(GREY, L.host, H.host);
    const c = st(H.conn); if (c) out += line(c === 'local' ? GREEN : AMBER, L.connection, c === 'local' ? L.local : c === 'cloud' ? L.cloud : c);
    const a = st(H.access); if (a) out += line(a === 'full' ? GREEN : AMBER, L.access_mode, a === 'full' ? L.full : L.ro_mode);
    const v = H.version || st(H.ver); if (v) out += line(GREY, L.version, v);
    const sp = st(H.spec); if (sp && sp !== 'unknown') out += line(GREY, L.spec_revision, sp);
    if (H.hubkey) { const [rgb, t] = exp(H.hubkey); out += line(rgb, L.hubkey_label, t); }
    if (H.token) { const [rgb, t] = exp(H.token); out += line(rgb, L.cloud_login, t); }
    out += line(GREY, L.devices, H.devices);
    if (H.appliances) out += line(GREY, L.appliances, H.appliances);
    if (H.covers || H.invert) out += line(GREY, L.invert, H.invert ? L.yes : L.no);
    return out;`;
  const ok = `(states['${H.conn}'] || {}).state === 'cloud' ? '255,179,0' : '102,187,106'`;
  const cards = [heading(h.title, "mdi:router-wireless"),
    luxPanel({ entity: update[0], update, htmlJs: html, rgbJs: H.conn ? ok : "'144,164,174'" })];
  const sections = [{ type: "grid", cards }];
  // no title on the graph itself: it renders twice the size of the other headings
  if (h.hub.connection) sections.push({ type: "grid", cards: [heading(T(l, "connection_7d"), "mdi:lan-connect"),
    { type: "history-graph", hours_to_show: 168, entities: [{ entity: h.hub.connection, name: T(l, "connection") }] }] });
  return { title: T(l, "tech"), path: "teknik", icon: "mdi:cog", type: "sections", max_columns: 2, sections };
}

function luxDiagnosticsView(h, l, problemReport) {
  const devs = h.devices.filter((d) => d.entities.reachable || d.entities.battery_low)
    .map((d) => ({ n: html(d.name), a: html(d.area || T(l, "other")), r: d.entities.reachable || null, b: d.entities.battery_low || null }));
  const update = devs.flatMap((d) => [d.r, d.b]).filter(Boolean);
  const L = { seen: T(l, "seen"), battery: `${T(l, "battery")} ${T(l, "battery_low")}`, none: T(l, "no_problems") };
  const common = `${PANEL_JS}
    const D = ${JSON.stringify(devs)}, L = ${JSON.stringify(L)};
    const off = (d) => d.r && (states[d.r] || {}).state === 'off';
    const low = (d) => d.b && (states[d.b] || {}).state === 'on';`;
  const problems = `(() => { ${common} return D.some((d) => off(d) || low(d)); })()`;
  const attention = `${common}
    let out = '';
    for (const d of D) {
      if (off(d)) { const t = ((states[d.r] || {}).attributes || {}).last_seen;
        out += row(RED, '<b>' + d.n + '</b> ' + muted('· ' + d.a + (t ? ' · ' + L.seen + ' ' + when(t) : ''))); }
      if (low(d)) out += row(AMBER, '<b>' + d.n + '</b> ' + muted('· ' + d.a + ' · ' + L.battery));
    }
    return out || row(GREEN, L.none);`;
  const list = `${common}
    const areas = [];
    for (const d of D) { let g = areas.find((x) => x.a === d.a); if (!g) { g = { a: d.a, d: [] }; areas.push(g); } g.d.push(d); }
    return areas.map((g) => '<div style="font-size:11px;letter-spacing:0.08em;text-transform:uppercase;color:var(--secondary-text-color);margin:10px 0 4px">' + g.a + '</div>' +
      '<div style="display:flex;flex-wrap:wrap;gap:4px 14px">' + g.d.map((d) =>
        '<span style="display:inline-flex;gap:7px;align-items:flex-start">' + dot(off(d) ? RED : low(d) ? AMBER : GREEN) + '<span>' + d.n + '</span></span>').join('') +
      '</div>').join('');`;
  return { title: T(l, "diagnostics"), path: "diagnostik", icon: "mdi:stethoscope", type: "sections", max_columns: 2,
    sections: [
      { type: "grid", cards: [heading(T(l, "problems"), "mdi:alert-circle-outline"),
        luxPanel({ entity: update[0], update, htmlJs: attention, rgbJs: `${problems} ? '239,83,80' : '102,187,106'` }),
        ...(problemReport ? [luxButton({ name: T(l, "report_problem"), icon: "mdi:email-alert-outline", rgb: "255,179,0",
          tap_action: reportAction })] : [])] },
      { type: "grid", cards: [heading(T(l, "devices"), "mdi:format-list-bulleted"),
        luxPanel({ entity: update[0], update, htmlJs: list, rgbJs: "'144,164,174'" })] }] };
}

async function defined(tag, ms) {
  if (customElements.get(tag)) return true;
  return Promise.race([customElements.whenDefined(tag).then(() => true),
    new Promise((res) => setTimeout(() => res(false), ms))]);
}

// Cleans the hub as the websocket command sent it: entities that no longer have a state (orphaned registry
// entries) are dropped together with devices left empty, and unnamed devices get a readable name.
// Pruning only applies when Home Assistant has states at all.
function normalise(h, hass, l) {
  const states = (hass && hass.states) || {};
  const pruning = Object.keys(states).length > 0;
  const alive = (id) => !pruning || Object.prototype.hasOwnProperty.call(states, id);
  h.rules = (h.rules || []).filter(alive);
  h.scenes = (h.scenes || []).filter(alive);
  h.devices = (h.devices || []).map((d) => ({
    ...d,
    name: !d.name || /^[\s?]*$/.test(String(d.name)) ? T(l, "unnamed") : d.name,
    entities: Object.fromEntries(Object.entries(d.entities || {}).filter(([, id]) => alive(id))),
  })).filter((d) => !pruning || Object.keys(d.entities).length);
  return h;
}

class CozifyHubDashboardStrategy extends HTMLElement {
  static async generate(config, hass) {
    const l = lang(hass, config.language);
    let hubs = [];
    let problemReport = false;
    try {
      const res = await hass.callWS({ type: `${DOMAIN}/dashboard` });
      hubs = res.hubs || [];
      problemReport = res.problem_report === true;
    } catch (err) {
      hubs = [];
    }
    if (!hubs.length) {
      return { title: NAME, views: [{ title: T(l, "home"), cards: [{ type: "markdown", content: T(l, "no_hub") }] }] };
    }
    const h = normalise(hubs.find((x) => x.entry_id === config.entry_id) || hubs[0], hass, l);
    const lux = config.luxury !== false && await defined("button-card", 1500);
    const views = [homeView(h, l, lux, hass), sensorsView(h, l, lux)];
    if (config.advanced) views.push(rulesView(h, l, lux, hass), techView(h, l, lux), diagnosticsView(h, l, lux, problemReport));
    views.push(settingsView(h, l, lux, problemReport));
    return { title: hubs.length > 1 ? h.title : NAME, views };
  }

  static async getConfigElement() {
    return document.createElement(`${TYPE}-strategy-editor`);
  }
}

class CozifyHubStrategyEditor extends HTMLElement {
  set hass(hass) { this._hass = hass; this._render(); }

  setConfig(config) { this._config = config; this._render(); }

  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (ev) => {
        this._config = { ...this._config, ...ev.detail.value };
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: this._config }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    const l = lang(this._hass, this._config.language);
    this._form.hass = this._hass;
    this._form.data = { advanced: false, luxury: true, ...this._config };
    this._form.schema = [
      { name: "advanced", selector: { boolean: {} } },
      { name: "luxury", selector: { boolean: {} } },
      { name: "language", selector: { select: { mode: "dropdown", options: [
        { value: "sv", label: "Svenska" }, { value: "fi", label: "Suomi" }, { value: "en", label: "English" }] } } },
      { name: "entry_id", selector: { config_entry: { integration: DOMAIN } } },
    ];
    this._form.computeLabel = (s) => T(l, `opt_${s.name}`);
  }
}

if (!customElements.get(`ll-strategy-dashboard-${TYPE}`)) {
  customElements.define(`ll-strategy-dashboard-${TYPE}`, CozifyHubDashboardStrategy);
  customElements.define(`${TYPE}-strategy-editor`, CozifyHubStrategyEditor);
  window.customStrategies = window.customStrategies || [];
  window.customStrategies.push({
    type: TYPE,
    strategyType: "dashboard",
    name: NAME,
    description: T(lang(document.querySelector("home-assistant")?.hass), "strategy_desc"),
    documentationURL: "https://github.com/mstendah/cozify-hub-ha-dev",
  });
}

// Lets the tests (node) read the dictionaries and the language choice; the browser has no `module`.
if (typeof module !== "undefined" && module.exports) module.exports = { STR, lang, T };
