import asyncio
import functools
import http.client
import inspect
import json
import os
import sys
import threading
import websockets
import http.cookiejar as cookielib

__all__ = ('OpenShock',)

_USER_AGENT = 'SimpleOpenShockPY/0.0.1'

@functools.lru_cache
def get_cookiejar():
    cookie_jar = cookielib.CookieJar()
    return cookie_jar

def create_loop():
    def _loop_thread_func(loop):
        asyncio.set_event_loop(loop)
        loop.run_forever()
        loop.close()

    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=_loop_thread_func, args=(loop,), daemon=True)
    thread.start()
    return loop

def close_loop(loop):
    if sys.version_info < (3, 7):
        all_tasks = functools.partial(asyncio.Task.all_tasks, loop)
    else:
        all_tasks = functools.partial(asyncio.all_tasks, loop)
    progress = True
    while progress:
        progress = False
        tasks = all_tasks()
        for task in tasks:
            if task.cancel():
                progress = True
    asyncio.run_coroutine_threadsafe(loop.shutdown_asyncgens(), loop)
    asyncio.run_coroutine_threadsafe(loop.shutdown_default_executor(300), loop)
    loop.stop()

class OpenShockLiveControl:
    def __init__(self, openshock, hub_id=None, hub_lcg=None, *, requested_tps=None, shocker_id=None):
        if hub_lcg is None:
            hub_lcg = openshock.get_lcg_for_hub(hub_id)

        self.openshock = openshock
        self.hub_id = hub_id
        self.hub_lcg = hub_lcg
        self.shocker_id = shocker_id
        self.requested_tps = requested_tps

        self.connected = None
        self.device_latency = None
        self.own_latency = None
        self.tps = None

        self.shocker_states = {}
        self._server_states = {}

        self.loop = create_loop()

        self.iter = None
        self.sock = None
        self._loop_run(self._connect())

    def _shocker_id(self):
        if self.shocker_id is not None:
            return self.shocker_id
        return self.openshock.shocker_id

    def _loop_run(self, coro):
        asyncio.run_coroutine_threadsafe(coro, self.loop)

    async def _connect(self):
        global _USER_AGENT

        uri = 'wss://' + self.hub_lcg + '/1/ws/live/' + self.hub_id
        if self.requested_tps is not None:
            uri += '?tps=' + str(int(self.requested_tps))
        origin = 'https://openshock.app/#/dashboard/shockers/own'
        headers = {
            'Accept': '*/*',
            'User-Agent': _USER_AGENT,
        }
        if self.openshock.api_key:
            headers['OpenShockToken'] = self.openshock.api_key
        elif self.openshock.session_token:
            headers['Cookie'] = 'openShockSession=' + self.openshock.session_token
        else:
            raise RuntimeError('No api key or session token!')

        connection = websockets.connect(
            uri,
            origin=origin,
            user_agent_header=_USER_AGENT,
            additional_headers=headers
        )
        self.iter = aiter(connection)
        self.sock = await anext(self.iter)

        asyncio.get_running_loop().create_task(self._receive_loop())
        asyncio.get_running_loop().create_task(self._update_loop())

    async def _receive_loop(self):
        while True:
            try:
                msg = await self.sock.recv()
                await self._handle_msg(json.loads(msg))
            except websockets.ConnectionClosedOK:
                pass
            except websockets.ConnectionClosed:
                if self.iter is None:
                    return None
                self.sock = await self.iter.__anext__()
                self._server_states.clear()
                await self._send_updates()

    async def _update_loop(self):
        while True:
            try:
                deadline = await self._get_next_deadline()
                now = asyncio.get_running_loop().time()
                if deadline > now:
                    await asyncio.sleep(deadline - now)
                await self._send_updates()
            except websockets.ConnectionClosedOK:
                pass
            except websockets.ConnectionClosed:
                if self.iter is None:
                    return None
                self.sock = await self.iter.__anext__()
                self._server_states.clear()
                await self._send_updates()

    async def _get_next_deadline(self):
        stopped = set(self._server_states.keys()) - set(self.shocker_states.keys())
        if stopped:
            return 0

        now = asyncio.get_running_loop().time()
        if not self.shocker_states and not self._server_states:
            return now + 0.1

        tps = self.tps if self.tps is not None else 10
        interval = 1 / tps
        until = now + interval
        for shocker_id, state in self.shocker_states.items():
            if state is None:
                continue
            if state['state'] == 'stop':
                del self.shocker_states[shocker_id]

            state_until = state.get('until')
            if state_until is not None and state_until < until:
                until = state_until

            last_update = state.get('last_update')
            if last_update is not None and last_update + interval < until:
                until = last_update + interval
        return until

    async def _send_updates(self):
        now = asyncio.get_running_loop().time()
        for shocker_id, state in dict(self.shocker_states).items():
            if state is None:
                continue
            if state['state'] == 'stop':
                del self.shocker_states[shocker_id]
            state_until = state.get('until')
            if state_until is not None and state_until < now:
                del self.shocker_states[shocker_id]

        commands = []
        stopped = set(self._server_states.keys()) - set(self.shocker_states.keys())
        for shocker_id in stopped:
            commands.append(('Stop', 0, shocker_id))
        for shocker_id, state in self.shocker_states.items():
            if state['state'] == 'stop':
                commands.append(('Stop', 0, shocker_id))
            elif state['state'] == 'shock':
                commands.append(('Shock', state['intensity'], shocker_id))
            elif state['state'] == 'vibrate':
                commands.append(('Vibrate', state['intensity'], shocker_id))
            elif state['state'] == 'sound':
                commands.append(('Sound', 0, shocker_id))

        await self._async_send_bulk_frame(commands)

        for shocker_id, state in self.shocker_states.items():
            state['last_update'] = now

    def _handle_frame(self, frame):
        shocker_id = frame['Shocker']
        type = frame['Type']
        intensity = frame['Intensity']
        if type == 'Stop':
            del self._server_states[shocker_id]
        elif type == 'Shock':
            self._server_states[shocker_id] = {
                'state': 'shock',
                'intensity': intensity,
            }
        elif type == 'Vibrate':
            self._server_states[shocker_id] = {
                'state': 'vibrate',
                'intensity': intensity,
            }
        elif type == 'Sound':
            self._server_states[shocker_id] = {
                'state': 'sound',
            }
        else:
            assert False

    def _handle_sent_request(self, request):
        request_type = request['RequestType']
        data = request.get('Data')
        if request_type == 'Frame':
            self._handle_frame(data)
        elif request_type == 'BulkFrame':
            for frame in data:
                self._handle_frame(frame)

    async def _send(self, request_type, data=None):
        request = {
            'RequestType': request_type,
        }
        if data is not None:
            request['Data'] = data
        for _ in range(10):
            try:
                await self.sock.send(json.dumps(request))
                self._handle_sent_request(request)
                return
            except websockets.ConnectionClosedOK:
                pass
            except websockets.ConnectionClosed:
                if self.iter is None:
                    return None
                self.sock = await self.iter.__anext__()
        await self.sock.send(request)
        self._handle_sent_request(request)

    async def _handle_msg(self, msg):
        response_type = msg['ResponseType']
        data = msg.get('Data')
        if response_type == 'Ping':
            await self._handle_ping(msg)
        elif response_type == 'DeviceNotConnected':
            await self._handle_device_not_connected(msg)
        elif response_type == 'DeviceConnected':
            await self._handle_device_connected(msg)
        elif response_type == 'LatencyAnnounce':
            await self._handle_latency_announce(msg)
        elif response_type == 'TPS':
            await self._handle_tps(msg)
        else:
            print(response_type, data)

    async def _handle_ping(self, msg):
        data = msg['Data']
        await self._send('Pong', data)

    async def _handle_device_not_connected(self, _msg):
        self.connected = False

    async def _handle_device_connected(self, _msg):
        self.connected = True

    async def _handle_latency_announce(self, msg):
        data = msg['Data']
        self.device_latency = int(data['DeviceLatency'])
        self.own_latency = int(data['OwnLatency'])

    async def _handle_tps(self, msg):
        data = msg['Data']
        self.tps = int(data['Client'])

    def _make_shocker_id_list(self, shocker_id):
        if shocker_id is None:
            shocker_id = self._shocker_id()

        if isinstance(shocker_id, (bytes, bytearray, memoryview)):
            shocker_id = bytes(shocker_id).decode('utf-8')
        if isinstance(shocker_id, str):
            shocker_id = [shocker_id]

        return list(shocker_id)

    async def _async_send_frame(self, shocker_id, type, intensity):
        shocker_ids = self._make_shocker_id_list(shocker_id)
        if len(shocker_ids) != 1:
            commands = [(type, intensity, shocker_ids)]
            return await self._async_send_bulk_frame(commands)

        frame = {
            'Shocker': shocker_ids[0],
            'Type': type,
            'Intensity': intensity,
        }

        await self._send('Frame', frame)

    def _send_frame(self, shocker_ids, type, intensity, *, shocker_id=None):
        self._loop_run(self._async_send_frame(shocker_ids, type, intensity))

    async def _async_send_bulk_frame(self, commands):
        frames = []
        for command in commands:
            if len(command) == 3:
                type, intensity, shocker_id = command
            else:
                type, intensity = command
                shocker_id = None

            shocker_ids = self._make_shocker_id_list(shocker_id)
            for shocker in shocker_ids:
                frames.append({
                    'Shocker': shocker,
                    'Type': type,
                    'Intensity': intensity,
                })
        if not frames:
            return

        if len(frames) == 1:
            frame = frames[0]
            shocker_id = frame['Shocker']
            type = frame['Type']
            intensity = frame['Intensity']
            return await self._async_send_frame(shocker_id, type, intensity)

        await self._send('BulkFrame', frames)

    def _send_bulk_frame(self, commands, *, wait=False):
        self._loop_run(self._async_send_bulk_frame(commands))

    def stop(self, *, shocker_id=None):
        shocker_ids = self._make_shocker_id_list(shocker_id)
        for shocker_id in shocker_ids:
            assert shocker_id
            del self.shocker_states[shocker_id]
        self._send_frame(shocker_ids, 'Stop', 0)

    def shock(self, intensity, duration=None, *, shocker_id=None):
        now = self.loop.time()
        if duration is not None:
            until = now + (duration / 1000)
        else:
            until = None

        #intensity = min(100, max(0, round(float(intensity) * 100)))

        shocker_ids = self._make_shocker_id_list(shocker_id)
        for shocker_id in shocker_ids:
            assert shocker_id
            self.shocker_states[shocker_id] = {
                'state': 'shock',
                'until': until,
                'last_update': now,
                'intensity': intensity,
            }

        self._send_frame(shocker_ids, 'Shock', intensity)

    def vibrate(self, intensity, duration=None, *, shocker_id=None):
        now = self.loop.time()
        if duration is not None:
            until = now + (duration / 1000)
        else:
            until = None

        #intensity = min(100, max(0, round(float(intensity) * 100)))

        shocker_ids = self._make_shocker_id_list(shocker_id)
        for shocker_id in shocker_ids:
            assert shocker_id
            self.shocker_states[shocker_id] = {
                'state': 'vibrate',
                'until': until,
                'last_update': now,
                'intensity': intensity,
            }

        self._send_frame(shocker_ids, 'Vibrate', intensity)

    def sound(self, duration=None, *, shocker_id=None):
        now = self.loop.time()
        if duration is not None:
            until = now + (duration / 1000)
        else:
            until = None

        shocker_ids = self._make_shocker_id_list(shocker_id)
        for shocker_id in shocker_ids:
            assert shocker_id
            self.shocker_states[shocker_id] = {
                'state': 'sound',
                'until': until,
                'last_update': now,
            }

        self._send_frame(shocker_ids, 'Sound', 0)

    def close(self):
        try:
            if self.iter is not None:
                try:
                    self._loop_run(self.iter.close())
                except Exception:
                    pass
            self.iter = None
            sock = self.sock
            self.sock = None
            if sock is not None:
                self._loop_run(sock.close())
        finally:
            loop = self.loop
            self.loop = None
            if loop is not None:
                close_loop(loop)

class OpenShock:
    def __init__(self, shocker_id=None, api_key=None, session_token=None, gateway='api.openshock.app'):
        self.gateway = gateway
        self.api_key = api_key
        self.session_token = session_token
        self.shocker_id = shocker_id
        assert self.api_key or self.session_token

    def _send_request(self, path, body=None):
        global _USER_AGENT

        headers = {
            'Content-Type': 'application/json',
            'Accept': '*/*',
            'User-Agent': _USER_AGENT,
        }
        if self.api_key:
            headers['OpenShockToken'] = self.api_key
        elif self.session_token:
            headers['Cookie'] = 'openShockSession=' + self.session_token
        else:
            raise RuntimeError('No api key or session token!')

        conn = http.client.HTTPSConnection(self.gateway)
        if body is not None:
            conn.request('POST', path, body, headers)
        else:
            conn.request('GET', path, None, headers)
        return conn.getresponse()

    @staticmethod
    def _check_response_status(response):
        if response.status != 200 or response.getheader('Content-Type') == 'application/problem+json':
            print(response.getheaders())
            raise Exception(response.read().decode('utf-8'))

    def _send_command(self, command, intensity, duration, exclusive=True, *, shocker_id=None):
        if shocker_id is None:
            shocker_id = self.shocker_id

        intensity = min(100, max(0, round(float(intensity) * 100)))
        duration = min(65535, max(0, round(float(duration) * 1000)))
        if duration < 300:
            return

        if isinstance(shocker_id, (bytes, bytearray, memoryview)):
            shocker_id = bytes(shocker_id).decode('utf-8')
        if isinstance(shocker_id, str):
            shocker_id = [shocker_id]

        shocks = []
        for shocker in shocker_id:
            shocks.append({
                'id': shocker,
                'type': command,
                'intensity': intensity,
                'duration': duration,
                'exclusive': bool(exclusive),
            })
        if not shocks:
            return

        payload = {
            'shocks': shocks,
            'customName': None,
        }

        response = self._send_request('/2/shockers/control', json.dumps(payload))
        type(self)._check_response_status(response)

    def stop(self, *, shocker_id=None, no_log=False):
        if no_log:
            live = self.start_live_control(shocker_id=shocker_id)
            live.stop(shocker_id=shocker_id)
            return
        self._send_command('Stop', 0, 0.3, shocker_id=shocker_id)

    def shock(self, intensity, duration, *, shocker_id=None, no_log=False):
        if no_log:
            live = self.start_live_control(shocker_id=shocker_id)
            live.shock(intensity, shocker_id=shocker_id)
            return
        self._send_command('Shock', intensity, duration, shocker_id=shocker_id)

    def vibrate(self, intensity, duration, *, shocker_id=None, no_log=False):
        if no_log:
            live = self.start_live_control(shocker_id=shocker_id)
            live.vibrate(intensity, shocker_id=shocker_id)
            return
        self._send_command('Vibrate', intensity, duration, shocker_id=shocker_id)

    def sound(self, duration, *, shocker_id=None, no_log=False):
        if no_log:
            live = self.start_live_control(shocker_id=shocker_id)
            live.sound(shocker_id=shocker_id)
            return
        self._send_command('Sound', 0, duration, shocker_id=shocker_id)

    def get_hub_for_shocker(self, shocker_id):
        response = self._send_request('/1/shockers/own')
        type(self)._check_response_status(response)
        response = json.loads(response.read().decode('utf-8'))
        data = response['data']
        for hub in data:
            shockers = hub['shockers']
            if any(x['id'] == shocker_id for x in shockers):
                return hub['id']
        raise KeyError('shocker not found on any hub!')

    def get_lcg_for_hub(self, hub_id):
        response = self._send_request('/1/devices/' + hub_id + '/lcg')
        type(self)._check_response_status(response)
        response = json.loads(response.read().decode('utf-8'))
        return response['data']['gateway']

    def start_live_control(self, *, hub_id=None, hub_lcg=None, requested_tps=None, shocker_id=None):
        return OpenShockLiveControl(
            self,
            hub_id=hub_id,
            hub_lcg=hub_lcg,
            requested_tps=requested_tps,
            shocker_id=shocker_id
        )
