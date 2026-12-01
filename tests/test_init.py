"""Messages du webhook -> entités, catalogue (ajout / retrait), déclencheurs, commandes."""

from homeassistant.components.device_automation import DeviceAutomationType
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import async_capture_events, async_get_device_automations

from custom_components.baguette_c3.const import DOMAIN, EVENT_SPELL

from .conftest import HOST, STATUS, URI, WAND_ID, WEBHOOK_ID


async def _setup(hass, entry, aioclient_mock):
    aioclient_mock.post(f"http://{HOST}/api/webhook", exc=TimeoutError)  # elle dort
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _post(client, msg):
    resp = await client.post(f"/api/webhook/{WEBHOOK_ID}", json=msg)
    assert resp.status == 200


def _eid(hass, platform, key):
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{WAND_ID}_{key}")


async def test_webhook_flow(hass: HomeAssistant, entry, aioclient_mock, hass_client_no_auth, internal_url) -> None:
    await _setup(hass, entry, aioclient_mock)
    client = await hass_client_no_auth()
    awake = _eid(hass, "binary_sensor", "awake")
    assert hass.states.get(awake).state == "off"

    await _post(client, {"event": "status", "id": WAND_ID, "status": STATUS})
    await hass.async_block_till_done()
    assert hass.states.get(awake).state == "on"
    assert hass.states.get(_eid(hass, "sensor", "battery_voltage")).state == "3.85"
    assert hass.states.get(_eid(hass, "sensor", "battery_level")).state == "61"
    assert hass.states.get(_eid(hass, "sensor", "model")).state == "2"
    dev = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, WAND_ID)})
    assert dev.sw_version == "0.2.0"

    # catalogue : une image par sort
    await _post(client, {"event": "catalog", "id": WAND_ID, "spells": {"lumos": URI, "nox": URI}})
    await hass.async_block_till_done()
    lumos_img = _eid(hass, "image", "spell_image_lumos")
    assert lumos_img and _eid(hass, "image", "spell_image_nox")
    img_client = await hass_client_no_auth()
    token = hass.states.get(lumos_img).attributes["access_token"]
    resp = await img_client.get(f"/api/image_proxy/{lumos_img}?token={token}")
    assert resp.status == 200
    assert resp.content_type == "image/svg+xml"
    assert (await resp.read()).startswith(b"<svg")

    # sort : capteur, image d'entité, entité événement, événement du bus
    events = async_capture_events(hass, EVENT_SPELL)
    await _post(
        client,
        {
            "event": "spell",
            "id": WAND_ID,
            "spell": "lumos",
            "confidence": 0.94,
            "aimed": True,
            "pitch": 12.5,
            "battery": 3.84,
        },
    )
    await hass.async_block_till_done()
    last = hass.states.get(_eid(hass, "sensor", "last_spell"))
    assert last.state == "lumos"
    assert last.attributes["entity_picture"] == URI
    assert last.attributes["confidence"] == 94
    ev = hass.states.get(_eid(hass, "event", "spell"))
    assert ev.attributes["event_type"] == "lumos"
    assert ev.attributes["event_types"] == ["lumos", "nox"]
    assert len(events) == 1 and events[0].data["device_id"] == dev.id

    # déclencheurs d'appareil : un par sort + « un sort lancé »
    triggers = await async_get_device_automations(hass, DeviceAutomationType.TRIGGER, dev.id)
    subtypes = {t.get("subtype") for t in triggers if t["domain"] == DOMAIN}
    assert subtypes == {None, "lumos", "nox"}

    # sort supprimé du catalogue : son image disparaît
    await _post(client, {"event": "catalog", "id": WAND_ID, "spells": {"lumos": URI}})
    await hass.async_block_till_done()
    assert _eid(hass, "image", "spell_image_nox") is None
    assert _eid(hass, "image", "spell_image_lumos")

    # veille
    await _post(client, {"event": "sleep", "id": WAND_ID, "battery": 3.83})
    await hass.async_block_till_done()
    assert hass.states.get(awake).state == "off"
    assert hass.states.get(_eid(hass, "switch", "learning")).state == "unavailable"


async def test_other_wand_ignored(hass: HomeAssistant, entry, aioclient_mock, hass_client_no_auth) -> None:
    await _setup(hass, entry, aioclient_mock)
    client = await hass_client_no_auth()
    await _post(client, {"event": "spell", "id": "ffffffffffff", "spell": "lumos"})
    await hass.async_block_till_done()
    assert hass.states.get(_eid(hass, "sensor", "last_spell")).state == "unknown"


async def test_device_trigger_fires(hass: HomeAssistant, entry, aioclient_mock, hass_client_no_auth) -> None:
    from homeassistant.components import automation
    from homeassistant.setup import async_setup_component

    await _setup(hass, entry, aioclient_mock)
    client = await hass_client_no_auth()
    await _post(client, {"event": "catalog", "id": WAND_ID, "spells": {"lumos": URI, "nox": URI}})
    dev = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, WAND_ID)})
    calls = async_capture_events(hass, "test_lumos")
    assert await async_setup_component(
        hass,
        automation.DOMAIN,
        {
            automation.DOMAIN: [
                {
                    "triggers": [
                        {
                            "platform": "device",
                            "domain": DOMAIN,
                            "device_id": dev.id,
                            "type": "spell_cast",
                            "subtype": "lumos",
                        }
                    ],
                    "actions": [{"event": "test_lumos"}],
                }
            ]
        },
    )
    await _post(client, {"event": "spell", "id": WAND_ID, "spell": "nox", "confidence": 0.9})
    await hass.async_block_till_done()
    assert not calls
    await _post(client, {"event": "spell", "id": WAND_ID, "spell": "lumos", "confidence": 0.9})
    await hass.async_block_till_done()
    assert len(calls) == 1


async def test_learning_switch(hass: HomeAssistant, entry, aioclient_mock, hass_client_no_auth) -> None:
    await _setup(hass, entry, aioclient_mock)
    client = await hass_client_no_auth()
    await _post(client, {"event": "status", "id": WAND_ID, "status": STATUS})
    await hass.async_block_till_done()
    aioclient_mock.post(f"http://{HOST}/api/mode", json={**STATUS, "mode": "learning", "learnLabel": "wingardium"})
    await hass.services.async_call(
        "text", "set_value", {"entity_id": _eid(hass, "text", "learn_label"), "value": "wingardium"}, blocking=True
    )
    await hass.services.async_call("switch", "turn_on", {"entity_id": _eid(hass, "switch", "learning")}, blocking=True)
    call = [c for c in aioclient_mock.mock_calls if str(c[1]).endswith("/api/mode")][-1]
    assert call[2] == {"mode": "learning", "label": "wingardium"}
    assert hass.states.get(_eid(hass, "switch", "learning")).state == "on"


async def test_state_survives_restart(hass: HomeAssistant, entry, aioclient_mock, hass_client_no_auth) -> None:
    await _setup(hass, entry, aioclient_mock)
    client = await hass_client_no_auth()
    await _post(client, {"event": "catalog", "id": WAND_ID, "spells": {"lumos": URI}})
    await _post(client, {"event": "spell", "id": WAND_ID, "spell": "lumos", "confidence": 0.9})
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(_eid(hass, "sensor", "last_spell")).state == "lumos"
    assert _eid(hass, "image", "spell_image_lumos")
