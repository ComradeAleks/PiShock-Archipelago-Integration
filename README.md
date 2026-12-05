# Archipelago + PiShock Integration

This program allows you to integrate [PiShock](https://pishock.com) and [OpenShock](https://openshock.org) devices with the [Archipelago Randomizer](https://archipelago.gg), enabling in-game events like deathlink or item/trap collection to trigger your device (such as for vibration, beeping, or general activation).

## Important Rules

* Do not use words related to self-harm to describe problems and/or discussing this program while within the archipelago discord server (“PiShock,” is ofcourse still allowed). Use alternative terms like `activation`, `device`, or similar.

---

## Setup Instructions

1. **Install the newest release.**
2. **Open the configuration file** (`pishock_config.yaml`) and (`archipelago_config.yaml`) in any text editor (VS Code is recommended for clarity).
3. **Fill out the necessary fields** as described below.

**Important** All ShareCodes must be Claimed for this to work, claim them by going to your PiShock Controll panel, then Click the three lines in bottom left corner and click Shared Code, place your sharecode within there and it should be good.

---

## YAML Configuration Guide

### `archipelago`

Configure your connection to the Archipelago multiworld server. (`archipelago_config.yaml`)

```yaml
archipelago:
  server: archipelago.gg    # The server you are connecting to. you must specify ws:// if connecting to a non-secure server
  room_code: 1235           # Your Archipelago room code
  name: YourName            # Your player name in the Archipelago session
  password: null            # Password for the room (use null if no password)
```

---

### `PiShock`

These are your credentials for PiShock.  (`pishock_config.yaml`)

```yaml
pishock:
  username: YourPiShockName # Your PiShock account username
  api_key: YourAPIKEY       # Your unique API key (you get it from the website under "Account")
  client_id: 12345          # Your Hub client ID
```

You can find these on your [PiShock dashboard](https://pishock.com/#/login).

### `OpenShock`

Your [OpenShock API token key](https://openshock.app/settings/api-tokens) and the [Hub ID](https://openshock.app/hubs) (click the 3 dot menu and then "Copy ID").
```yaml
openshock:
  api_key: YourAPIToken
  hub_id: YourHubID
```

---

### `devices`

Define each PiShock or OpenShock device you want to use.  (`pishock_config.yaml`)

```yaml
device_profiles:
  DeviceName1: # Device name can be anything you want       
    device_id: 12345        # this is the id of your PiShock or OpenShock device.
    share_code: ShareCode   # this is the sharecode of The same PiShock device. Not used for OpenShock.
# just copy the block under for every device profile you want, but dont forget the spaces.
  DeviceName2:
    device_id: 12345        
    share_code: ShareCode   

activation_profiles:
  _Beep:  # activation name can be anything you want.
    mode: 2                 # 0 = activation, 1 = vibrate, 2 = beep
    intensity: 100          # 0–100 (100 is max) (intensity is ignored for beep)
    duration: 1000          # In milliseconds (1000ms = 1 second)
# just copy the block under for every actication profile you want, but dont forget the spaces.
  _Vibrate:
    mode: 1
    intensity: 100
    duration: 1000
```

* The names you use for devices listed in `deathlink`, `traps` and `otherChecks` is a combination of the device profile name and the activation profile name, like so. `DeviceName1_Beep`, `DeviceName1_Vibrate`, `DeviceName2_Beep`, `DeviceName2_Vibrate` .
* You can add as many device and activation profiles as needed by repeating the format under `device_profiles:` and `activation_profiles:`.
* **Important** when adding more device and activation profiles, make sure the names of each of the profiles are unique, such as `DeviceName1`, `DeviceName2`, `_Beep`, `_Vibrate`
* You can specify custom `activation_profiles:` in your achipelago_config.yaml. If there are any activation profiles named the same in both `pishock_config.yaml` and `archipelago_config.yaml`, the one in `archipelago_config.yaml` takes precedence.

---

### `deathlink/trapLink`

Configure which devices activate when a *DeathLink* or/and *TrapLink* event occurs (shared player deaths/shared player traps) (`archipelago_config.yaml`).

```yaml
deathlink:
  activated: false               
  devices: [DeviceName1_Beep, DeviceName2_Beep]
```
```yaml
trapLink:
  activated: false               
  devices: [DeviceName1_Beep, DeviceName2_Beep]
```

* Set `activated` to `true` to enable DeathLink/trapLink or `false` to dsable it.
* List all device names you want to activate with a comma and space `, ` inbetween. The device name is your device profile name and activation profile name put together, like `DeviceName1_Beep`.
* **Important:** Do not use the same device profile multiple times on the same link.

---

### `traps`

Traps allow you to bind in-game checks (like item checks or Trap items) to your devices. (`archipelago_config.yaml`)

```yaml
traps:
  trap-1:
    name: Item_check-1                    # name of the item check
    for_self: true                        # true/false if its for you
    devices: [DeviceName1_Beep, DeviceName2_Beep] # devices to trigger
  trap-2:
    name: Item_check-2
    for_self: false
    devices: [DeviceName1_Beep, DeviceName2_Beep]
  trap-3:
    names:                    # In this instance, you can sepcify multiple item check names that trigger a set of devices.
      - Item_check-3
      - Item_check-4
      - Item_check-5
    for_self: true
    devices: [DeviceName1_Beep, DeviceName2_Beep]
```

* The **name** must exactly match the item check name as it appears in the Archipelago client or game logic.
*  You can specify a list of **item names** using the `names:` option instead of `name:`
* **for_self** should be `true` if its an item that is for yourself, and `false` if the item check is for someone else
* Device names must be your device profile name and activation profile name put together, like `DeviceName1_Beep`.
* You can assign multiple devices to one trap, or reuse devices across different traps, but you CAN NOT use the same device profile twice or more in one trap.
* you can add as many item checks as you want, but remember to have them under `traps:` and remember that `trap-(number)` needs to have a unique number

---

### `Other checks`

**OtherChecks** lets you set up devices to activate on ALL other item checks that has something to do with you, that isnt already triggered by an existing item check from the traps section.  (`archipelago_config.yaml`)

```yaml
OtherChecks:
  activated: false                        # true/false if activated or not
  send/receive: all                       # send, receive, all
  devices: [DeviceName1_Beep, DeviceName2_Beep]   # devices to trigger
```
* **activated** should be `true` if you want other items to activate the PiShock devices or `false`, if you dont want that.
* **send/receive** should be `send` if you want only items you send to others to trigger the devices, `receive` if you want only items you receive to trigger the devices, or `all` if you want all items that has something to do with you to trigger the devices.
* **devices** works like previously where you can not use the same device profile multiple times, and the device name needs to be your device profile name and activation profile name put together, like `DeviceName1_Beep`.

---

## Example:

(`pishock_config.yaml`)
```yaml
device_profiles:
  Belt:
    device_id: 12345
    share_code: ABCDEF1234

activation_profiles:
  _Vibrate:
    mode: 1
    intensity: 75
    duration: 1500
```

(`archipelago_config.yaml`)
```yaml
traps:
  trap-1:
    name: Bee trap
    for_self: true
    devices: [Belt_Vibrate]
```

* You can now duplicate (`archipelago_config.yaml`), customize it for each game. Alternate archipelago configuration yamls can be dragged and dropped onto the binary to use that configuration.

---

## Support

If you run into any issues:

* **Open an Issue** on GitHub.
* **Ask on Discord:** You can find me in the Archipelago Randomizer or PiShock Discord servers. Feel free to ping me directly on the mod page or in support channels, do NOT send me friend requests or try to dm me.

* **Archipelago server:** PiShock intigration.
* **PiShock server:** Archipelago intigration. 

---

## Disclaimer

This program is intended for **fun, and for enhancing gameplay**

* **Do not** use this program in any way that could lead to harm or injury.
* If you experience pain or discomfort, **stop use immediately**.
* Do **not** use this program if you have any medical conditions, implanted devices, as per PiShock regulations.
* **I do not**  support any sort of self harm and/or suicidal thoughts, and if you do or think of doing that, you should seek out help immediately.

Always use PiShock responsibly. You are responsible for your own safety.

ENJOY!
