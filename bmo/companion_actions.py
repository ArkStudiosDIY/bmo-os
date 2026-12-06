"""Recognize explicit BMO commands and match installed titles."""
import re
import unicodedata


def normalize(text):
    clean = unicodedata.normalize('NFKD', text.casefold())
    return ' '.join(re.findall(r'[a-z0-9]+', clean.encode('ascii', 'ignore').decode()))


def action_request(text):
    phrase = normalize(text)
    # Whisper sometimes writes the spoken address as "Emo" or "ABMO". Only strip
    # these at the start; the remaining phrase must still be an explicit command.
    phrase = re.sub(
        r'^(?:(?:(?:hey|hi|ok|okay) )?(?:bmo|b mo|b m o|bemo|beemo|be mo|emo|abmo) '
        r'|please |can you |could you |would you )+', '', phrase)
    phrase = re.sub(r'^let s ', '', phrase).removesuffix(' please')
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
    if phrase in ('open spotify on my pc', 'open spotify on my computer'):
        return 'pc_app', 'spotify'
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
        'open spotify': 'spotify', 'open music': 'spotify', 'show spotify': 'spotify',
        'open the game library': 'games', 'open the arcade': 'games', 'open games': 'games',
        'open the pi desktop': 'desktop', 'open pi desktop': 'desktop', 'show the pi desktop': 'desktop',
        'open home': 'home', 'open home dashboard': 'home', 'show my lights': 'home',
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
