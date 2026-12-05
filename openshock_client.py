import asyncio
from openshock import OpenShock
import settings
from client_base import BaseShockerClient

class OpenShockClient(BaseShockerClient):
    def __init__(self):
        self.openshock = OpenShock(api_key = settings.openshock_api_key)
        self.openshock_live = None
        self._lock = asyncio.Lock()

    async def connect(self, retry_interval=5):
        self.openshock_live = self.openshock.start_live_control(hub_id = settings.openshock_hub_id)

    async def send_activation_now(self, commands: list[list[str | int]], repeating: bool = False):
        print(commands)

        if self.openshock_live == None:
            return

        sleep_time = max([x[5] for x in commands]) / 1000

        async with self._lock:
            try:
                for cmd in commands:
                    shocker_id = cmd[1]
                    intensity = cmd[4]
                    durMs = cmd[5]
                    match cmd[3]: # Operation
                        case 0: # Zap
                            self.openshock_live.shock(intensity, durMs, shocker_id = shocker_id)
                        case 1: # Vibrate
                            self.openshock_live.vibrate(intensity, durMs, shocker_id = shocker_id)
                        case 2: # Beep
                            self.openshock_live.sound(durMs, shocker_id = shocker_id)

                print(f"Activation sent successfully, waiting for {sleep_time} seconds.")
                await asyncio.sleep(sleep_time)
                return {}
            except asyncio.TimeoutError:
                print("Timed out waiting for server response.")
                return {"IsError": True, "Message": "Timed out waiting for response."}
            except Exception as e:
                print("Send error:", e)
                return {"IsError": True, "Message": str(e)}

