"""English, Swedish and Finnish: every user-visible text, entity names, exceptions and the disclaimer.

The English source is strings.json (translations/en.json is the same file). Swedish and Finnish must
have every key of it, with the same placeholders, and must really be translated.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations

from custom_components.cozify_hub_dev import report
from custom_components.cozify_hub_dev.const import DOMAIN

from .conftest import RULE, SOCKET
from .test_controls import with_controls  # noqa: F401  (fixture: the hub with curtains, fans, heat pumps ...)

PKG = Path(__file__).parent.parent / "custom_components" / "cozify_hub_dev"
FIXTURES = Path(__file__).parent / "fixtures"
LANGUAGES = ("sv", "fi")
PLACEHOLDER = re.compile(r"\{[^{}]*\}")

# Values that are legitimately the same as the English text, per language (path -> why).
SAME_AS_ENGLISH: dict[str, dict[str, str]] = {
    "sv": {
        "config.flow_title": "only a placeholder",
        "options.step.init.title": "the product name",
        "entity.binary_sensor.siren.name": "siren is the Swedish word too",
        "entity.binary_sensor.signal.name": "signal is the Swedish word too",
        "entity.switch.signal.name": "signal is the Swedish word too",
        "entity.sensor.ventilation_mode.state.boost": "boost is used as it is in Swedish",
        "entity.fan.ventilation.state_attributes.preset_mode.state.boost": "boost is used as it is in Swedish",
        "entity.climate.aircon.state_attributes.fan_mode.state.norm": "normal is the Swedish word too",
    },
    "fi": {
        "config.flow_title": "only a placeholder",
        "options.step.init.title": "the product name",
    },
}


def _load(name: str) -> dict:
    return json.loads((PKG / name).read_text(encoding="utf-8"))


def _flat(node, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in node.items():
        if isinstance(value, dict):
            out.update(_flat(value, f"{prefix}{key}."))
        else:
            out[f"{prefix}{key}"] = value
    return out


STRINGS = _load("strings.json")
FILES = {"en": _load("translations/en.json"), "sv": _load("translations/sv.json"), "fi": _load("translations/fi.json")}


def test_english_translation_is_the_source():
    assert (PKG / "translations/en.json").read_text(encoding="utf-8") == (PKG / "strings.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_key_is_translated(language):
    source, other = _flat(STRINGS), _flat(FILES[language])
    assert sorted(set(source) - set(other)) == [], f"{language}.json lacks keys"
    assert sorted(set(other) - set(source)) == [], f"{language}.json has keys that strings.json does not"
    for path, text in other.items():
        assert isinstance(text, str) and text.strip(), (language, path, "empty")
        assert set(PLACEHOLDER.findall(text)) == set(PLACEHOLDER.findall(source[path])), (language, path)
        if text == source[path]:
            assert path in SAME_AS_ENGLISH[language], f"{language}: {path} is still the English text"
    # the allow-list must not go stale
    assert set(SAME_AS_ENGLISH[language]) <= set(source)
    assert {p for p, t in other.items() if t == source[p]} == set(SAME_AS_ENGLISH[language])


@pytest.mark.parametrize("language", ("en", *LANGUAGES))
def test_texts_have_no_apostrophes_html_or_bad_names(language):
    for path, text in _flat(FILES[language]).items():
        assert "'" not in text and "’" not in text and "‘" not in text, (language, path)
        assert "<" not in text and ">" not in text, (language, path)
        for word in ("Cozify Han", "Cozify-HAN", "Cozify Hub (dev)"):
            assert word not in text, (language, path, word)


def test_swedish_and_finnish_use_the_home_assistant_terms():
    sv = json.dumps(FILES["sv"], ensure_ascii=False).lower()
    fi = json.dumps(FILES["fi"], ensure_ascii=False).lower()
    assert "hubb" in sv and "entitet" in sv and "integration" in sv
    assert "keskitin" in fi and "entiteet" in fi and "integraatio" in fi
    assert "hub " not in fi.replace("cozify hub ", "")  # the Finnish word is keskitin


# ------------------------------------------------------------------ structure (as hassfest checks it)

TOP_KEYS = {"config", "options", "selector", "services", "device_automation", "entity", "exceptions"}
ENTITY_PLATFORMS = {"binary_sensor", "number", "switch", "sensor", "event", "fan", "climate", "cover", "light",
                    "valve", "scene"}
SLUG = re.compile(r"^[a-z0-9_]+$")


@pytest.mark.parametrize("language", ("en", *LANGUAGES))
def test_structure_matches_what_hassfest_accepts(language):
    data = FILES[language]
    assert set(data) <= TOP_KEYS
    for platform, entities in data["entity"].items():
        assert platform in ENTITY_PLATFORMS, platform
        for key, body in entities.items():
            assert SLUG.match(key), key
            assert set(body) <= {"name", "state", "state_attributes", "unit_of_measurement"}, (platform, key)
            assert isinstance(body.get("name", ""), str)
            for value in body.get("state", {}):
                assert SLUG.match(value), (platform, key, value)
            for attr, attr_body in body.get("state_attributes", {}).items():
                assert SLUG.match(attr) and set(attr_body) <= {"name", "state"}, (platform, key, attr)
                assert all(SLUG.match(v) for v in attr_body.get("state", {}))
    for key, body in data["exceptions"].items():
        assert SLUG.match(key) and set(body) == {"message"}, key
    for key, body in data["selector"].items():
        assert SLUG.match(key) and set(body) == {"options"}, key
        assert all(SLUG.match(v) for v in body["options"])
    # a repair issue that can be fixed has no description; this integration has no repair issues at all
    assert "issues" not in data
    for step in (*data["config"]["step"].values(), *data["options"]["step"].values()):
        assert set(step) <= {"title", "description", "data", "data_description", "menu_options", "sections"}
    assert set(data["device_automation"]) == {"trigger_type"}


@pytest.mark.parametrize("language", ("en", *LANGUAGES))
def test_every_service_and_field_is_described(language):
    services = yaml.safe_load((PKG / "services.yaml").read_text(encoding="utf-8"))
    text = FILES[language]["services"]
    assert set(text) == set(services)
    for name, body in services.items():
        assert text[name]["name"] and text[name]["description"]
        assert set(text[name]["fields"]) == set(body["fields"]), name
        for field in text[name]["fields"].values():
            assert field["name"] and field["description"]


def test_selector_translation_keys_used_in_code_and_services_exist():
    services = (PKG / "services.yaml").read_text(encoding="utf-8")
    used = set(re.findall(r"translation_key: (\w+)", services))
    used |= set(re.findall(r'pick\("(\w+)"', (PKG / "config_flow.py").read_text(encoding="utf-8")))
    used.add("entity_names")                                 # the entity names option (CONF_ENTITY_NAMES)
    assert used == set(STRINGS["selector"])
    assert set(STRINGS["selector"]["entity_names"]["options"]) == {"english", "language"}
    assert set(STRINGS["selector"]["on_off"]["options"]) == {"on", "off"}
    assert set(STRINGS["selector"]["report_area"]["options"]) == set(report.AREAS)
    assert set(STRINGS["selector"]["report_when"]["options"]) == set(report.WHENS)


def test_exception_keys_used_in_code_exist():
    used: set[str] = set()
    for name in ("services.py", "coordinator.py"):  # entity_defs.py has translation keys of entities too
        used |= set(re.findall(r'translation_key="(\w+)"', (PKG / name).read_text(encoding="utf-8")))
    used |= set(re.findall(r'RuleError\([^)]*?"(rule_\w+)"\)', (PKG / "rules.py").read_text(encoding="utf-8")))
    used.add("rule_invalid")
    assert used and used <= set(STRINGS["exceptions"]), used - set(STRINGS["exceptions"])
    assert set(STRINGS["exceptions"]) == used  # nothing unused is left behind


# ------------------------------------------------------------------ the disclaimer

DISCLAIMER = {
    "en": ("Cozify HUB for Home Assistant is a contribution by Cozify to the Home Assistant ecosystem. "
           "It is not covered by the professional support of Cozify. It is supported on a best-effort basis "
           "and is open to the community for further development."),
    "sv": ("Cozify HUB för Home Assistant är ett bidrag från Cozify till Home Assistant-ekosystemet. "
           "Den omfattas inte av Cozifys professionella support. Den stöds efter bästa förmåga och är öppen "
           "för vidareutveckling av communityn."),
    "fi": ("Cozify HUB Home Assistantille on Cozifyn panos Home Assistant -ekosysteemiin. "
           "Cozifyn ammattimainen tuki ei kata sitä. Sitä tuetaan parhaan kyvyn mukaan, "
           "ja se on avoin yhteisölle jatkokehitystä varten."),
}
BEST_EFFORT = {"en": "best-effort basis", "sv": "bästa förmåga", "fi": "parhaan kyvyn mukaan"}


@pytest.mark.parametrize("language", ("en", *LANGUAGES))
def test_disclaimer_is_in_the_first_step_and_in_discovery(language):
    steps = FILES[language]["config"]["step"]
    assert DISCLAIMER[language] in steps["user"]["description"]
    assert DISCLAIMER[language] in steps["discovery_confirm"]["description"]
    report_page = FILES[language]["options"]["step"]["report_problem"]["description"]
    assert BEST_EFFORT[language] in report_page
    # the mail texts are not touched: the disclaimer is for the pages, not for the report
    for step in ("report_fits", "report_file"):
        assert DISCLAIMER[language] not in FILES[language]["options"]["step"][step]["description"]


@pytest.mark.parametrize("language", ("en", *LANGUAGES))
async def test_flow_shows_the_disclaimer_in_the_language_of_home_assistant(hass: HomeAssistant, language):
    hass.config.language = language
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form" and result["step_id"] == "user"
    texts = await async_get_translations(hass, language, "config", [DOMAIN])
    assert DISCLAIMER[language] in texts[f"component.{DOMAIN}.config.step.user.description"]


def test_docs_carry_the_disclaimer():
    readme = " ".join((Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8").split())  # joined lines
    assert "## Disclaimer" in readme and DISCLAIMER["en"].replace("the professional support of Cozify", "Cozify's professional support") in readme
    assert readme.index("## Disclaimer") < readme.index("## Installation")
    assert "best-effort" in (Path(__file__).parent.parent / "docs" / "PROBLEM_REPORT.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ entity names

BASELINE = json.loads((FIXTURES / "entity_baseline.json").read_text(encoding="utf-8"))
# the same texts the translations give (English source); the Swedish and Finnish names of a few entities
NAMES = {
    # (domain, unique id ending): {language: friendly name}
    ("sensor", "_co2"): {"en": "Air quality sensor Carbon dioxide", "sv": "Air quality sensor Koldioxid", "fi": "Air quality sensor Hiilidioksidi"},
    ("sensor", "_battery_voltage"): {"en": "Air quality sensor Battery voltage", "sv": "Air quality sensor Batterispänning", "fi": "Air quality sensor Pariston jännite"},
    ("binary_sensor", "_battery_low"): {"en": "Air quality sensor Battery low", "sv": "Air quality sensor Lågt batteri", "fi": "Air quality sensor Paristo vähissä"},
    ("sensor", "_energy_today"): {"en": "Coffee machine plug Energy today", "sv": "Coffee machine plug Energi idag", "fi": "Coffee machine plug Energia tänään"},
    ("sensor", "_connection"): {"en": "Test Hub Connection", "sv": "Test Hub Anslutning", "fi": "Test Hub Yhteys"},
    ("sensor", "_access_mode"): {"en": "Test Hub Access mode", "sv": "Test Hub Åtkomstläge", "fi": "Test Hub Käyttötila"},
    ("switch", "_read_only"): {"en": "Test Hub Read-only mode", "sv": "Test Hub Skrivskyddat läge", "fi": "Test Hub Vain luku -tila"},
    ("switch", f"_rule_{RULE}"): {"en": "Test Hub Rule: Coffee watcher", "sv": "Test Hub Regel: Coffee watcher", "fi": "Test Hub Sääntö: Coffee watcher"},
    ("event", "_alert_event"): {"en": "Doorbell Doorbell", "sv": "Doorbell Ringklocka", "fi": "Doorbell Ovikello"},
    ("number", "_set_playVolume"): {"en": "Siren Volume", "sv": "Siren Volym", "fi": "Siren Äänenvoimakkuus"},
    ("switch", "_set_playMute"): {"en": "Siren Mute", "sv": "Siren Ljud av", "fi": "Siren Mykistys"},
    ("number", "_set_setpointTemp"): {"en": "Room setpoint Setpoint", "sv": "Room setpoint Börvärde", "fi": "Room setpoint Asetusarvo"},
    ("binary_sensor", "_appliance_running"): {"en": "Coffee machine plug Appliance running", "sv": "Coffee machine plug Apparat igång", "fi": "Coffee machine plug Kodinkone käynnissä"},
    # named by Home Assistant from the device class
    ("sensor", "_humidity"): {"en": "Air quality sensor Humidity", "sv": "Air quality sensor Luftfuktighet", "fi": "Air quality sensor Kosteus"},
    ("sensor", "_active_power"): {"en": "Coffee machine plug Power", "sv": "Coffee machine plug Effekt", "fi": "Coffee machine plug Teho"},
    # named after the device or by the user in the hub: not translated
    ("scene", "scene_30000000-0000-4000-8000-000000000001"): {"en": "Test Hub Evening", "sv": "Test Hub Evening", "fi": "Test Hub Evening"},
}


def _find(hass: HomeAssistant, domain: str, ending: str) -> str:
    reg = er.async_get(hass)
    for ent in reg.entities.values():
        if ent.platform == DOMAIN and ent.domain == domain and ent.unique_id.endswith(ending):
            return ent.entity_id
    raise AssertionError((domain, ending))


@pytest.mark.parametrize("language", ("en", "sv", "fi"))
async def test_entity_names_follow_the_language_of_home_assistant(hass: HomeAssistant, entry, with_controls, language):  # noqa: F811
    hass.config.language = language
    hass.config_entries.async_update_entry(entry, options={"appliance_devices": [SOCKET], "entity_names": "language"})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    for (domain, ending), names in NAMES.items():
        state = hass.states.get(_find(hass, domain, ending))
        assert state is not None, (domain, ending)
        assert state.attributes["friendly_name"] == names[language], (domain, ending, language)
    assert hass.states.get("climate.heat_pump").attributes["friendly_name"] == "Heat pump"  # the device name


@pytest.mark.parametrize("read_only", (False, True))
@pytest.mark.parametrize("language", ("sv", "fi"))
async def test_states_and_presets_are_translated(hass: HomeAssistant, entry, with_controls, language, read_only):  # noqa: F811
    """Enum sensors, fan presets and the climate preset have translations for every value they can have."""
    hass.config.language = language
    hass.config_entries.async_update_entry(entry, options={"read_only": read_only})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    texts = _flat(FILES[language])
    reg = er.async_get(hass)
    checked = 0
    for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
        state = hass.states.get(ent.entity_id)
        if state is None or not ent.translation_key:
            continue
        prefix = f"entity.{ent.domain}.{ent.translation_key}"
        for option in state.attributes.get("options", []) if ent.domain == "sensor" else []:
            assert f"{prefix}.state.{option}" in texts, (ent.entity_id, option)
            checked += 1
        if ent.domain == "fan":
            for preset in state.attributes.get("preset_modes") or []:
                assert f"{prefix}.state_attributes.preset_mode.state.{preset}" in texts, (ent.entity_id, preset)
                checked += 1
        if ent.domain == "climate":
            for preset in state.attributes.get("preset_modes") or []:
                if preset != "none":
                    assert f"{prefix}.state_attributes.preset_mode.state.{preset}" in texts, (ent.entity_id, preset)
                    checked += 1
    assert checked >= (14 if read_only else 8)


async def test_every_translation_key_in_use_has_a_name(hass: HomeAssistant, entry, ro_entry, with_controls):  # noqa: F811
    """Entities that carry a translation key and a name from it: the key exists (also read-only mirrors)."""
    for config_entry in (entry,):
        hass.config_entries.async_update_entry(config_entry, options={"appliance_devices": [SOCKET]})
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
    reg = er.async_get(hass)
    nameless_by_design = {"fan": {"ventilation"}, "climate": {"aircon"}}
    for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
        if ent.translation_key:
            body = STRINGS["entity"][ent.domain][ent.translation_key]
            assert "name" in body or ent.translation_key in nameless_by_design.get(ent.domain, ()), ent.entity_id


async def test_read_only_mirrors_have_translated_names(hass: HomeAssistant, ro_entry, with_controls):  # noqa: F811
    hass.config.language = "sv"
    hass.config_entries.async_update_entry(ro_entry, options={"read_only": True, "appliance_devices": [SOCKET], "entity_names": "language"})
    assert await hass.config_entries.async_setup(ro_entry.entry_id)
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    seen = {}
    for ent in er.async_entries_for_config_entry(reg, ro_entry.entry_id):
        if ent.translation_key:
            seen[(ent.domain, ent.translation_key)] = ent.original_name
            body = STRINGS["entity"][ent.domain][ent.translation_key]
            assert "name" in body or ent.translation_key in {"ventilation", "aircon"}, ent.entity_id
    assert seen[("sensor", "setpoint")] == "Börvärde" and seen[("sensor", "volume")] == "Volym"
    assert seen[("sensor", "cover_position")] == "Läge" and seen[("binary_sensor", "rule")] == "Regel: Coffee watcher"
    assert seen[("sensor", "ventilation_mode")] == "Ventilationsläge" and seen[("sensor", "fan_speed")] == "Fläktläge"
    assert seen[("sensor", "valve_opening")] == "Öppning" and seen[("sensor", "target_temperature")] == "Måltemperatur"
    assert seen[("binary_sensor", "mute")] == "Ljud av" and seen[("sensor", "aircon_mode")] == "Läge"


async def test_rule_name_follows_a_rename_in_the_hub(hass: HomeAssistant, entry, setup):  # noqa: F811
    eid = _find(hass, "switch", f"_rule_{RULE}")
    assert hass.states.get(eid).attributes["friendly_name"] == "Test Hub Rule: Coffee watcher"
    hub = setup
    hub.rules_data[RULE]["config"]["name"] = "Night heating"
    coordinator = entry.runtime_data
    await coordinator.async_refresh()
    coordinator.rules[RULE]["config"]["name"] = "Night heating"
    coordinator.async_update_listeners()
    await hass.async_block_till_done()
    assert hass.states.get(eid).attributes["friendly_name"] == "Test Hub Rule: Night heating"


# ------------------------------------------------------------------ nothing that identifies an entity changed


def _plain(entity_id: str) -> str:
    """Newer Home Assistant puts the area name in front of a new entity id (office_...), older ones do not."""
    return re.sub(r"^(\w+)\.office_", r"\1.", entity_id)


def _snapshot(hass: HomeAssistant, config_entry) -> dict[str, dict]:
    reg = er.async_get(hass)
    out = {}
    for ent in er.async_entries_for_config_entry(reg, config_entry.entry_id):
        state = hass.states.get(ent.entity_id)
        out[ent.unique_id] = {
            "domain": ent.domain, "entity_id": _plain(ent.entity_id), "original_name": ent.original_name,
            "friendly_name": state.attributes.get("friendly_name") if state else None,
        }
    return out


def _baseline(mode: str) -> dict[str, dict]:
    return {uid: {**item, "entity_id": _plain(item["entity_id"])} for uid, item in BASELINE[mode].items()}


async def test_unique_ids_entity_ids_and_english_names_are_unchanged(hass: HomeAssistant, entry, with_controls):  # noqa: F811
    """The baseline was recorded from 0.6.1 (before the names were moved to translations)."""
    hass.config_entries.async_update_entry(entry, options={"appliance_devices": [SOCKET]})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _snapshot(hass, entry) == _baseline("full")


async def test_unique_ids_entity_ids_and_english_names_are_unchanged_read_only(hass: HomeAssistant, ro_entry, with_controls):  # noqa: F811
    hass.config_entries.async_update_entry(ro_entry, options={"read_only": True, "appliance_devices": [SOCKET]})
    assert await hass.config_entries.async_setup(ro_entry.entry_id)
    await hass.async_block_till_done()
    assert _snapshot(hass, ro_entry) == _baseline("read_only")


@pytest.mark.parametrize("language", ("sv", "fi", "de"))
async def test_names_and_ids_are_english_by_default_in_every_language(hass: HomeAssistant, entry, with_controls, language):  # noqa: F811
    """Entity names default to English whatever the language of Home Assistant is: ids, original names and
    friendly names are the same as in the English baseline."""
    hass.config.language = language
    hass.config_entries.async_update_entry(entry, options={"appliance_devices": [SOCKET]})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _snapshot(hass, entry) == _baseline("full")


async def test_the_language_option_gives_names_in_the_language_of_home_assistant(hass: HomeAssistant, entry, with_controls):  # noqa: F811
    """Only the names follow the option; entity ids stay English and the same, also after a change."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    before = {e.unique_id: e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}
    eid = _find(hass, "sensor", "_connection")
    assert hass.states.get(eid).attributes["friendly_name"] == "Test Hub Connection"
    hass.config.language = "fi"
    hass.config_entries.async_update_entry(entry, options={"entity_names": "language"})   # reloads the integration
    await hass.async_block_till_done()
    after = {e.unique_id: e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}
    assert before == after
    assert hass.states.get(eid).attributes["friendly_name"] == "Test Hub Yhteys"
    hass.config_entries.async_update_entry(entry, options={"entity_names": "english"})
    await hass.async_block_till_done()
    assert hass.states.get(eid).attributes["friendly_name"] == "Test Hub Connection"


async def test_a_name_the_user_gave_is_never_changed(hass: HomeAssistant, entry, with_controls):  # noqa: F811
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    eid = _find(hass, "sensor", "_connection")
    reg.async_update_entity(eid, name="My own name")
    hass.config.language = "sv"
    hass.config_entries.async_update_entry(entry, options={"entity_names": "language"})
    await hass.async_block_till_done()
    assert hass.states.get(eid).attributes["friendly_name"] == "My own name"


# ------------------------------------------------------------------ exceptions


async def test_service_errors_carry_translation_keys(hass: HomeAssistant, setup):  # noqa: F811
    from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "run_scene", {"scene": "does not exist"}, blocking=True)
    assert err.value.translation_domain == DOMAIN and err.value.translation_key == "not_found"
    assert err.value.translation_placeholders == {"ref": "does not exist"}
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "deploy_custom_rule", {"source": "x = 1"}, blocking=True)
    assert err.value.translation_key == "rule_source_no_class"
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "delete_rule", {"rule": RULE, "confirm": False}, blocking=True)
    assert err.value.translation_key == "confirm_required"
    assert issubclass(HomeAssistantError, Exception)


async def test_exception_message_is_translated(hass: HomeAssistant, setup):  # noqa: F811
    from homeassistant.exceptions import ServiceValidationError

    hass.config.language = "sv"
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "run_scene", {"scene": "Nope"}, blocking=True)
    texts = await async_get_translations(hass, "sv", "exceptions", [DOMAIN])
    assert texts[f"component.{DOMAIN}.exceptions.not_found.message"].format(**err.value.translation_placeholders) \
        == "\"Nope\" hittades inte på hubben."


async def test_hub_failures_reach_the_user_as_translated_errors(hass: HomeAssistant, setup):  # noqa: F811
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.cozify_hub_dev.api import CannotConnect

    async def broken(*_a, **_kw):
        raise CannotConnect("no route")

    setup.device_command = broken
    entity_id = _find(hass, "switch", f"{SOCKET}_switch")
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call("switch", "turn_off", {"entity_id": entity_id}, blocking=True)
    assert err.value.translation_key == "hub_error" and err.value.translation_placeholders == {"error": "no route"}


def test_nothing_in_python_picks_a_language_itself():
    """Interface text comes from translations. Only the problem report (English by design) states the
    language of Home Assistant, as a fact for support."""
    for path in PKG.glob("*.py"):
        if path.name == "report.py":
            continue
        text = path.read_text(encoding="utf-8")
        assert "config.language" not in text and ".language" not in text, path.name
