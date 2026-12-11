"""Recognize explicit BMO commands and match installed titles."""
import re
import unicodedata


def normalize(text):
    clean = unicodedata.normalize('NFKD', text.casefold())
    return ' '.join(re.findall(r'[a-z0-9]+', clean.encode('ascii', 'ignore').decode()))


def command_phrase(text):
    # Whisper sometimes writes the spoken address as "Emo" or "ABMO". Only strip
    # these at the start; the remaining phrase must still be an explicit command.
    return re.sub(
        r'^(?:(?:(?:hey|hi|ok|okay) )?(?:bmo|b mo|b m o|bemo|beemo|be mo|emo|abmo) '
        r'|please |(?:can|could|would) you |(?:can|could) we |let s |lets |let us |i d like (?:you )?to )+',
        '', normalize(text)).removesuffix(' please')


def command_candidate(text):
    return bool(re.match(
        r'^(?:open|launch|start|switch|show|bring|pull|put|load|play|pause|resume|continue|save|skip|stop|turn|dim|set|ring|mute|unmute)\b',
        command_phrase(text)))


def action_request(text):
    if re.fullmatch(r'(?:hey|hi|hello)(?: there)? (?:bmo|b mo|b m o|bemo|beemo|be mo|emo|abmo)', normalize(text)):
        return 'menu', ''
    phrase = command_phrase(text)
    game_actions = {
        'pause and save': 'save_game', 'pause and save the game': 'save_game',
        'save game': 'save_game', 'save the game': 'save_game', 'save my game': 'save_game',
        'save snapshot': 'save_game', 'pause game': 'pause_game', 'pause the game': 'pause_game',
        'resume game': 'resume_game', 'resume the game': 'resume_game',
        'keep playing': 'resume_game', 'continue game': 'resume_game',
        'game night': 'game_night', 'good night': 'good_night', 'goodnight': 'good_night',
        'volume up': 'up', 'turn it up': 'up', 'louder': 'up', 'turn up the volume': 'up',
        'volume down': 'down', 'turn it down': 'down', 'quieter': 'down', 'turn down the volume': 'down',
        'mute': 'mute', 'mute audio': 'mute', 'unmute': 'unmute', 'unmute audio': 'unmute',
    }
    if phrase in game_actions:
        action = game_actions[phrase]
        return ('system_volume', action) if action in ('up', 'down', 'mute', 'unmute') else (action, '')
    system_volume = re.fullmatch(r'(?:set )?(?:the )?(?:bmo |system )?volume (?:to )?(\d{1,3})(?: percent)?', phrase)
    if system_volume:
        return 'system_volume', str(min(100, int(system_volume[1])))
    resume = re.fullmatch(r'(?:continue|resume) (.+)', phrase)
    if resume and not re.search(r'\b(?:music|spotify|playback|song|track|playlist)\b', resume[1]):
        return 'continue_game', resume[1]
    spotify = re.fullmatch(
        r'(?:(?:open|launch|start|show|pull up|bring up|switch to) spotify|put spotify on)'
        r'(?: (?:for me|on (?:(?:my|the) )?(?:bmo|pi|raspberry pi|pc|computer|desktop)))?',
        phrase)
    if spotify:
        if phrase.endswith((' pc', ' computer', ' desktop')):
            return 'pc_app', 'spotify'
        return 'spotify', ''
    music = {
        'pause music': 'pause', 'pause the music': 'pause', 'pause spotify': 'pause',
        'stop music': 'pause', 'stop the music': 'pause',
        'turn off music': 'pause', 'turn off the music': 'pause',
        'resume music': 'resume', 'resume spotify': 'resume', 'play music': 'resume',
        'next song': 'next', 'skip song': 'next', 'skip this song': 'next', 'next track': 'next',
        'previous song': 'previous', 'previous track': 'previous',
        'show playlists': 'browse', 'open playlists': 'browse', 'play my playlist': 'browse',
        'show my playlists': 'browse',
    }
    if phrase in music:
        return 'music', music[phrase]
    if phrase in ('play liked songs', 'play my liked songs', 'play my likes', 'play liked music'):
        return 'music', 'liked'
    volume = re.fullmatch(r'(?:set )?(?:spotify|music) volume (?:to )?(\d{1,3})(?: percent)?', phrase)
    if volume:
        return 'music_volume', str(max(0, min(100, int(volume[1]))))
    playlist = re.fullmatch(r'play (?:my )?playlist (?:called )?(.+)', phrase)
    if not playlist:
        playlist = re.fullmatch(r'play (.+?) (?:playlist|on spotify)', phrase)
    if playlist:
        return 'music_playlist', playlist[1]
    pc = re.fullmatch(r'(?:open|launch) (discord|chrome|chatgpt|codex|crunchyroll|fmhy|calculator|file explorer)(?: on (?:my |the )?(?:pc|computer|desktop))?', phrase)
    if pc:
        return 'pc_app', {'codex': 'chatgpt', 'file explorer': 'explorer'}.get(pc[1], pc[1])
    group = re.fullmatch(r'(?:turn|switch) (on|off) (?:all (?:the |my )?lights|all lights)', phrase)
    if not group:
        trailing = re.fullmatch(r'(?:turn|switch) all (?:the |my )?lights (on|off)', phrase)
        group = trailing
    if group:return 'lights_all_' + group[1], ''
    level = re.fullmatch(r'(?:set|dim) (?:the |my )?(.+?) (?:brightness )?to (\d{1,3}) percent', phrase)
    if level:
        return 'light_brightness', f'{level[1]}|{max(1, min(100, int(level[2])))}'
    light = re.fullmatch(r'(?:turn|switch) (on|off) (?:the |my )?(.+)', phrase)
    if not light:
        trailing = re.fullmatch(r'(?:turn|switch) (?:the |my )?(.+?) (on|off)', phrase)
        if trailing:
            return 'light_' + trailing[2], trailing[1]
    elif light:
        return 'light_' + light[1], light[2]
    shortcuts = {
        'show the menu': 'menu', 'open the menu': 'menu', 'open menu': 'menu',
        'show me the menu': 'menu', 'show me at the menu': 'menu', 'show menu': 'menu',
        'open spotify': 'spotify', 'open music': 'spotify', 'show spotify': 'spotify',
        'open the game library': 'games', 'open the arcade': 'games', 'open games': 'games',
        'open the pi desktop': 'desktop', 'open pi desktop': 'desktop', 'show the pi desktop': 'desktop',
        'open home': 'home', 'open home dashboard': 'home', 'show my lights': 'lights',
        'open lights': 'lights', 'show lights': 'lights',
        'open camera': 'camera', 'open the camera': 'camera', 'show the camera': 'camera',
        'show camera': 'camera', 'show the camera feed': 'camera', 'camera mode': 'camera',
        'find my iphone': 'find_phone', 'find my phone': 'find_phone',
        'ring my iphone': 'find_phone', 'ring my phone': 'find_phone',
        'ping my iphone': 'find_phone', 'ping my phone': 'find_phone',
        'open bedside': 'bedside', 'bedtime': 'bedside',
        'go to sleep': 'sleep', 'sleep': 'sleep', 'sleep mode': 'sleep',
        'turn off the screen': 'sleep', 'turn the screen off': 'sleep',
        'open pc controls': 'pc_controls', 'show pc controls': 'pc_controls',
    }
    if phrase in shortcuts:
        return shortcuts[phrase], ''
    game = re.fullmatch(r'(?:play|launch|start) (.+)', phrase)
    if game and not re.search(r'\b(?:song|track|spotify|music|playlist|video|youtube)\b', game[1]):
        return 'game', game[1]
    return None


def matching_games(query, entries):
    def key(entry):
        title = re.sub(r'\s*\((?:USA|Europe|Japan|World|Rev\b[^)]*)\)\s*$', '', entry[0], flags=re.I)
        return normalize(title)
    exact = [entry for entry in entries if key(entry) == query]
    if exact:
        return exact
    return [entry for entry in entries if f' {query} ' in f' {key(entry)} ']
