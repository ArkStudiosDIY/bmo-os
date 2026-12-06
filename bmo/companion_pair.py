"""Pair a Pi-hosted Ask BMO through a trusted SSH loopback forward."""
from pathlib import Path
import threading

from .companion_client import ChatGPTPlan, CompanionError


def main():
    client = ChatGPTPlan(Path.home())
    try:
        client.authorize(lambda url: print(url, flush=True), threading.Event())
        print('Paired', flush=True)
        models = client.models()
        if not models:
            raise CompanionError('No eligible models were returned.')
        model = models[0][1]
        client.respond(model, [{'role': 'user', 'content': 'Say hello in one short sentence.'}], lambda _: None)
        print('Verified a reply using ChatGPT plan access.', flush=True)
    except CompanionError as error:
        print(str(error), flush=True)
        return 1
    except Exception:
        print('Sign-in could not finish. No credentials were printed.', flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
