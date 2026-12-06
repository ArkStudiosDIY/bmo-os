"""Private, sound-only iCloud adapter. Passwords are never persisted."""
import json
import logging
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path.home() / '.config/bmo/find-iphone'

def save(value):
    fd, temporary = tempfile.mkstemp(dir=ROOT)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream)
        os.replace(temporary, ROOT / 'target.json')
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def ring_selected(devices, saved):
    identifier = saved.get('device_id')
    if not identifier or identifier not in devices:
        return {'ok': False, 'setup': True, 'message': 'Choose your iPhone in setup first.'}
    phone = devices[identifier]
    if phone.device_type.lower() != 'iphone':
        return {'ok': False, 'setup': True, 'message': 'The selected device is not an iPhone. Choose it again.'}
    phone.play_sound(subject='BMO is finding your iPhone')
    return {'ok': True, 'message': f'Apple accepted the sound request for {phone.name}. '
            'If it is offline, the sound may wait until it reconnects.'}

def main():
    import fcntl
    from pyicloud import PyiCloudService
    os.umask(0o077)
    ROOT.mkdir(parents=True, exist_ok=True)
    os.chmod(ROOT, 0o700)
    logging.disable(logging.CRITICAL)
    lock = (ROOT / 'session.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(json.dumps({'ok': False, 'message': 'Phone setup or ringing is already open. Close that window first.'}), flush=True)
        return
    saved = json.loads((ROOT / 'target.json').read_text()) if (ROOT / 'target.json').exists() else {}
    api = None
    for line in sys.stdin:
        try:
            request = json.loads(line)
            action = request.get('action')
            if action == 'login':
                email = request.get('email', '').strip()
                if not email or not request.get('password'):
                    raise ValueError('Missing sign-in')
                api = PyiCloudService(email, request['password'], cookie_directory=str(ROOT / 'session'),
                                      authenticate=False, refresh_interval=None, with_family=False, locate=False)
                api.authenticate()
                saved = {'email': email}
                save(saved)
            elif api is None:
                if not saved.get('email'):
                    print(json.dumps({'ok': False, 'setup': True, 'message': 'Connect your Apple account, then choose your iPhone.'}), flush=True)
                    continue
                api = PyiCloudService(saved['email'], cookie_directory=str(ROOT / 'session'),
                                      authenticate=False, refresh_interval=None, with_family=False, locate=False)
                status = api.get_auth_status()
                if not status.get('authenticated') or status.get('requires_2fa'):
                    api = None
                    print(json.dumps({'ok': False, 'setup': True, 'message': 'Apple sign-in is needed again. Your password is not stored.'}), flush=True)
                    continue
            if action == 'verify':
                if not api.validate_2fa_code(request.get('code', '').strip()):
                    print(json.dumps({'ok': False, 'verify': True, 'message': 'Apple did not accept that code. Try the current code.'}), flush=True)
                    continue
                api.trust_session()
            if api.requires_2fa or api.requires_2sa:
                reply = {'ok': False, 'verify': True, 'message': 'Approve the Apple sign-in on a trusted device and enter its verification code here.'}
            else:
                devices = api.devices.devices
                if action == 'select':
                    identifier = request.get('device_id')
                    if identifier not in devices or devices[identifier].device_type.lower() != 'iphone':
                        raise ValueError('Choose an iPhone')
                    saved.update(device_id=identifier, device_name=devices[identifier].name)
                    save(saved)
                if action == 'ring':
                    reply = ring_selected(devices, saved)
                else:
                    reply = {'ok': True, 'selected': saved.get('device_id'),
                             'message': ('Saved: ' + saved['device_name']) if saved.get('device_name') else 'Choose your iPhone, then Save phone.',
                             'devices': [{'id': key, 'name': d.name, 'model': d.model_name}
                                         for key, d in devices.items() if d.device_type.lower() == 'iphone']}
        except Exception as exc:
            kind = type(exc).__name__
            if '2FA' in kind:
                reply = {'ok': False, 'verify': True, 'message': 'Enter the Apple verification code from your trusted device.'}
            elif 'Terms' in kind:
                reply = {'ok': False, 'setup': True, 'message': 'Apple requires updated terms. Review them yourself at iCloud.com, then reconnect here.'}
            else:
                reply = {'ok': False, 'setup': True, 'message': 'Apple could not complete this request. Check sign-in and internet access, then reconnect.', 'error_type': kind}
        print(json.dumps(reply), flush=True)

if __name__ == '__main__':
    main()
