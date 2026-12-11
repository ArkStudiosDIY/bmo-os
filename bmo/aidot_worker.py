"""Independent BMO AiDot session with local device control."""
import asyncio
import json
import logging
import os
from pathlib import Path
import sys
import tempfile
import ipaddress
import re
import aiohttp
from aidot.client import AidotClient
from aidot.const import CONF_DEVICE_LIST, CONF_ID, CONF_NAME
from aidot.aes_utils import aes_encrypt
from aidot.models.discover_model import DiscoverRequest


async def discover_local(client):
    """Supplement limited broadcast with requests on the Pi's own LAN."""
    proc = await asyncio.create_subprocess_exec('ip', '-j', '-4', 'address', 'show', 'up',
                                                 stdout=asyncio.subprocess.PIPE)
    output, _ = await proc.communicate()
    targets = set()
    settings = Path.home() / '.config/bmo/aidot-discovery.json'
    if settings.exists():
        for value in json.loads(settings.read_text()).get('targets', []):
            try:
                address = ipaddress.IPv4Address(value)
            except (ValueError, TypeError):
                continue
            if address.is_private and not address.is_loopback:
                targets.add(str(address))
    for interface in json.loads(output):
        for info in interface.get('addr_info', []):
            address = ipaddress.IPv4Address(info['local'])
            if address.is_private and not address.is_loopback:
                subnet = ipaddress.ip_network(f'{address}/{max(24, info["prefixlen"])}', strict=False)
                targets.update(str(host) for host in subnet.hosts())
    discovery = client._discover
    if discovery:
        await discovery.try_create_broadcast()
        protocol = discovery._broadcast_protocol
        request = DiscoverRequest.from_params(userId=protocol.user_id).to_dict()
        packet = aes_encrypt(json.dumps(request).encode(), protocol.aes_key)
        for target in targets:
            protocol.transport.sendto(packet, (target, 6666))
            await asyncio.sleep(0.003)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream)
        os.chmod(name, 0o600)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def persist_refreshed_session(client, path):
    # python-aidot invokes this callback with no arguments after updating login_info.
    client.set_token_fresh_cb(lambda: save(path, client.login_info))


async def set_group_power(devices, turn_on):
    async def one(item, device):
        name=item.get(CONF_NAME,'Light')
        try:
            if not device.connect_and_login and not device.connecting:
                device.update_ip_address(getattr(device,'_ip_address',None))
            for _ in range(20):
                if device.connect_and_login:break
                await asyncio.sleep(.25)
            if not device.connect_and_login:return {'name':name,'confirmed':False}
            await (device.async_turn_on() if turn_on else device.async_turn_off())
            for _ in range(12):
                await asyncio.sleep(.25)
                if device.status.online and bool(device.status.on)==turn_on:
                    return {'name':name,'confirmed':True}
        except Exception:
            pass
        return {'name':name,'confirmed':False}
    async def bounded(item,device):
        try:return await asyncio.wait_for(one(item,device),timeout=10)
        except asyncio.TimeoutError:return {'name':item.get(CONF_NAME,'Light'),'confirmed':False}
    return await asyncio.gather(*(bounded(item,device) for item,device in devices.values()))


async def main():
    logging.disable(logging.CRITICAL)
    path = Path.home() / '.config/bmo/aidot-session.json'
    client = None
    devices = {}
    last_discovery = 0.0
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
        try:
            while line := await asyncio.to_thread(sys.stdin.readline):
                try:
                    request = json.loads(line)
                    action = request.get('action')
                    device_name = None
                    if action == 'login':
                        if client:
                            await client.async_cleanup()
                        client = AidotClient(session, country_code='US', username=request['username'],
                                             password=request['password'])
                        token = await client.async_post_login()
                        save(path, token)
                        persist_refreshed_session(client, path)
                        devices = {}
                    elif client is None:
                        if not path.exists():
                            print(json.dumps({'ok': False, 'setup': True}), flush=True)
                            continue
                        client = AidotClient(session, token=json.loads(path.read_text()))
                        persist_refreshed_session(client, path)
                    if not devices:
                        listing = await client.async_get_all_device()
                        devices = {item[CONF_ID]: (item, client.get_device_client(item))
                                   for item in listing.get(CONF_DEVICE_LIST, []) if item.get('type') == 'light'}
                        await discover_local(client)
                        last_discovery = asyncio.get_running_loop().time()
                        await asyncio.sleep(3)
                    elif (action == 'home_status' and not all(device.status.online for _, device in devices.values())
                          and asyncio.get_running_loop().time() - last_discovery >= 15):
                        await discover_local(client)
                        last_discovery = asyncio.get_running_loop().time()
                    group_results=None
                    if action in ('home_all_on','home_all_off'):
                        await discover_local(client)
                        group_results=await set_group_power(devices,action=='home_all_on')
                        confirmed_count=sum(result['confirmed'] for result in group_results)
                        state='on' if action=='home_all_on' else 'off'
                        message=(f'All {len(group_results)} lights are {state}.' if group_results and confirmed_count==len(group_results)
                                 else f'{confirmed_count} of {len(group_results)} lights confirmed {state}. Check the remaining lights.')
                    if action in ('home_on', 'home_off', 'home_brightness'):
                        entity = request.get('entity')
                        if entity not in devices:
                            target = re.sub('[^a-z0-9]', '', str(request.get('name', '')).lower())
                            aliases = {'tinylamp': 'tinylampp', 'livingroomlamp': 'talllamp'}
                            target = aliases.get(target, target)
                            matches = [key for key, (item, _) in devices.items()
                                       if re.sub('[^a-z0-9]', '', item.get(CONF_NAME, '').lower()) == target]
                            if len(matches) != 1:
                                raise ValueError('Choose a named light.')
                            entity = matches[0]
                        item, device = devices[entity]
                        device_name = item.get(CONF_NAME, 'That light')
                        if not device.connect_and_login:
                            await discover_local(client)
                            if not device.connecting:
                                device.update_ip_address(getattr(device, '_ip_address', None))
                        for _ in range(20):
                            if device.connect_and_login:
                                break
                            await asyncio.sleep(.5)
                        if not device.connect_and_login:
                            raise ConnectionError('Light unavailable on the local network')
                        if action == 'home_on':
                            await device.async_turn_on()
                        elif action == 'home_off':
                            await device.async_turn_off()
                        else:
                            await device.async_set_brightness(round(max(1, min(100, int(request['brightness']))) * 255 / 100))
                        confirmed = False
                        for _ in range(10):
                            await asyncio.sleep(.25)
                            power_matches = device.status.on == (action != 'home_off')
                            level_matches = (action != 'home_brightness' or
                                             abs(device.status.dimming - round(int(request['brightness']) * 255 / 100)) <= 3)
                            if device.status.online and power_matches and level_matches:
                                confirmed = True
                                break
                        description = ('off' if action == 'home_off' else
                                       f'at {request["brightness"]} percent' if action == 'home_brightness' else 'on')
                        message = (f'{item.get(CONF_NAME, "Your light")} is {description}.' if confirmed else
                                   'The command was sent, but the light did not confirm the change.')
                    reply = {'ok': True, 'devices': [
                        {'id': key, 'name': item.get(CONF_NAME, 'AiDot light'),
                         'state': ('on' if device.status.on else 'off') if device.status.online else 'unavailable',
                         'brightness': device.status.dimming}
                        for key, (item, device) in devices.items()
                    ]}
                    if action in ('home_on', 'home_off', 'home_brightness'):
                        reply['message'] = message
                        reply['confirmed'] = confirmed
                    if group_results is not None:
                        reply.update(message=message,results=group_results,confirmed=bool(group_results) and all(r['confirmed'] for r in group_results))
                except ConnectionError:
                    reply = {'ok': False, 'message':
                             f'{device_name or "Your light"} is not reachable on the local network. '
                             'Leave its wall switch on and check that it responds in the AiDot app. '
                             'I could not change it.'}
                except Exception:
                    reply = {'ok': False, 'message': 'AiDot could not connect. Check sign-in, Wi-Fi, and that your lights are powered on.'}
                print(json.dumps(reply), flush=True)
        finally:
            if client:
                await client.async_cleanup()


if __name__ == '__main__':
    asyncio.run(main())
