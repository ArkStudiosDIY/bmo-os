# Pair Windows PC shortcuts

Run this on the Windows desktop account that can already connect to the Pi over SSH with a key. Use the same trusted hostname throughout.

1. Copy **scripts/bmo-pc-agent.py** into a private Windows folder outside the repo clone. Install Python and run **py -m pip install paramiko**.
2. Run **ssh pi-user@bmo.local** from Windows. Check the host fingerprint against the Pi before accepting it. Copy **known_hosts** from your Windows **.ssh** folder to **bmo-known-hosts** alongside the helper.
3. Create **bmo-connection.json** beside the helper with the Pi hostname, username, and the Windows SSH key file path. Keep the private key in your SSH folder.

   ~~~json
   {"host": "bmo.local", "user": "pi-user", "key": "C:/Users/you/.ssh/id_ed25519"}
   ~~~

4. Generate **bmo-pc-token.json** in the helper folder and copy it privately to the Pi. Replace **pi-user@bmo.local** with the same user and host from step 3.

   ~~~powershell
   py -c "import json,secrets; from pathlib import Path; Path('bmo-pc-token.json').write_text(json.dumps(dict(token=secrets.token_urlsafe(32))), encoding='utf-8')"
   ssh pi-user@bmo.local 'mkdir -p ~/.config/bmo; chmod 700 ~/.config/bmo'
   scp .\bmo-pc-token.json pi-user@bmo.local:.config/bmo/pc-controls.json
   ssh pi-user@bmo.local 'chmod 600 ~/.config/bmo/pc-controls.json'
   ~~~

5. Start the helper with **py bmo-pc-agent.py** while signed into Windows. Open **Home → PC shortcuts** on BMO and check for **PC connected**. Keep the helper running while using the fixed shortcuts. It connects to the Pi over reverse SSH and keeps the shortcut port on the Pi's loopback address.
