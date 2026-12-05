import asyncio
import settings

class BaseShockerClient:
    async def connect(self, retry_interval=5):
        pass

    async def reconnect(self):
        await asyncio.sleep(1)
        print("Attempting to reconnect...")
        await self.connect()

    async def close(self):
        if self.ws and not self.ws.closed:
            await self.ws.close()
        if self._recv_task:
            self._recv_task.cancel()
            try:
                await self._recv_task
            except asyncio.CancelledError:
                pass

    async def send_activation_now(self, commands: list[list[str | int]], repeating: bool = False):
        pass

    def get_device_commands(self, device_names):
        all_devices = settings.devices
        return [
            [
                device_name,
                device["device_id"],
                device["share_code"],
                device["mode"],
                device["intensity"],
                device["duration"]
            ]
            for name in device_names
            for device_name, device in all_devices.items()
            if device_name == name
        ]
    
async def send_activation(device_names: list[str], client: BaseShockerClient):
    try:
        commands = client.get_device_commands(device_names)
        await client.send_activation_now(commands)
        #print("device response:", resp)
    except Exception as e:
        print("Unhandled exception in send_activation:", e)
