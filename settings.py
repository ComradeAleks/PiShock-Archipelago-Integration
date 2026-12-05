import os
import requests
import yaml
import sys
from utils import PiShockAuthError, safe_load_unique, validate_pishock_config, validate_archipelago_config, ensure_pishock_config, ensure_archipelago_config

if getattr(sys, 'frozen', False):
    current_dir = os.path.dirname(sys.executable)
elif sys.argv[0].endswith(".pyz"):
    current_dir = os.path.dirname(sys.argv[0])
else:
    current_dir = os.path.dirname(os.path.abspath(__file__))

if len(sys.argv) > 1:
    archipelago_config_path = sys.argv[1]
    archipelago_config_ensured = True
else:
    archipelago_config_path = os.path.join(current_dir, "archipelago_config.yaml")
    archipelago_config_ensured = ensure_archipelago_config(archipelago_config_path)

    
pishock_config_path = os.path.join(current_dir, "pishock_config.yaml")
pishock_config_ensured = ensure_pishock_config(pishock_config_path)
if not pishock_config_ensured and not archipelago_config_ensured:
    raise ValueError("defaults for both pishock_config.yaml and archipelago_config.yaml were just created.")

if not pishock_config_ensured:
    raise ValueError("default pishock_config.yaml just created.")
    
if not archipelago_config_ensured:
    raise ValueError("default archipelago_config.yaml just created.")

# Load YAML
with open(pishock_config_path, 'r') as file:
    pishock_config = safe_load_unique(file, pishock_config_path)
    backends = validate_pishock_config(pishock_config)
    print(backends)
    
## PiShock configuration data
#PiShock variables:
if backends["pishock"]:
    pishock_name                = pishock_config["pishock"]["username"]
    pishock_api_key             = pishock_config["pishock"]["api_key"]
    pishock_hub_client_id       = pishock_config["pishock"]["client_id"]

#OpenShock variables:
if backends["openshock"]:
    openshock_api_key           = pishock_config["openshock"]["api_key"]
    openshock_hub_id            = pishock_config["openshock"]["hub_id"]

#devices:
devices             = pishock_config.get("devices", {})
device_profiles     = pishock_config.get("device_profiles", {})
activation_profiles = pishock_config.get("activation_profiles", {})

with open(archipelago_config_path, 'r') as file:
    archipelago_config = safe_load_unique(file, archipelago_config_path)
    validate_archipelago_config(archipelago_config, devices, device_profiles, activation_profiles)
    

## Archipelago configuration data
#Archipelago variables:
server_address      = archipelago_config["archipelago"].get("server", "archipelago.gg")
server_port         = archipelago_config["archipelago"].get("room_code", 38281)
archipelago_name    = archipelago_config["archipelago"]["name"]
password            = archipelago_config["archipelago"].get("password", None)

#deathlink variables:
DeathLink           = archipelago_config.get("deathlink", {"activated": False, "devices": []})
Deathlink_mode      = DeathLink.get("activated", False)
Deathlink_devices   = DeathLink.get("devices", [])

#trapLink variables:
TrapLink            = archipelago_config.get("trapLink", {"activated": False, "devices": []})
trapLink_mode       = TrapLink.get("activated", False)
trapLink_devices    = TrapLink.get("devices", [])

#Traps n items:
traps               = archipelago_config.get("traps", {})

#other items:
otherChecks         = archipelago_config.get("OtherChecks", {"activated": False, "send/receive": "all", "devices": []})


def pishock_fetch_user_id() -> str:
    """
    Fetches and returns your numeric PiShock UserID by validating
    the API key via the api.pishock.com/Account endpoint.
    """
    resp = requests.get(
        "https://api.pishock.com/Account",
        headers={"X-PiShock-Api-Key": pishock_api_key}
    )
    if resp.status_code in (401, 403):
        raise PiShockAuthError(
            f"PiShock rejected the API key (HTTP {resp.status_code}). "
            "Check api_key in pishock_config.yaml, and generate a new key if it was made before 2024-10-15."
        )
    resp.raise_for_status()  # will raise an HTTPError for 4xx/5xx

    data = resp.json()
    # The JSON payload should include something like {"UserId":"123456", ...}
    user_id = data.get("UserId") or data.get("userId") or data.get("ID") or data.get("UserID")
    if not user_id:
        raise ValueError(f"Unexpected response format: {data!r}")
    return str(user_id)

if backends["pishock"]:
    PISHOCK_USERID = pishock_fetch_user_id()

def pishock_fetch_share_client_ids() -> dict:
    try:
        resp = requests.get(
            "https://api.pishock.com/Share/GetShared",
            headers={"X-PiShock-Api-Key": pishock_api_key}
        )
        resp.raise_for_status()
        return {share["ShareCode"]: share["ClientId"] for share in resp.json()}
    except (requests.RequestException, ValueError, KeyError, TypeError) as ex:
        print(f"Could not look up hub IDs for share codes, using client_id {pishock_hub_client_id} for all devices: {ex}")
        return {}

if backends["pishock"]:
    pishock_share_client_ids = pishock_fetch_share_client_ids()
