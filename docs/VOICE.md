# Voice, music, and optional integrations

The base launcher runs without signed-in services. Run optional setup as the same desktop user that runs BMO. Keep service credentials and devices' pairing data private.

## Triangle button and local speech

The **triangle** starts a voice turn. Press it again to submit early, or to interrupt a spoken reply. **Ask BMO → Hey BMO** enables the wake phrase. **Ask BMO → Settings** controls whether BMO listens briefly after a spoken reply. Local commands such as **Open the camera**, **Open lights**, and **Volume down** use the launcher. For open-ended conversation or live search, choose **Sign in to ChatGPT** in Ask BMO. Account access can vary. The signed-in model receives transcribed text and recent conversation, while speech capture and synthesis run on the Pi.

### Install the speech runtimes on a Pi 4B

These paths match the launcher. The documented build used whisper.cpp **v1.8.3**, Vosk **0.3.45**, and Piper **1.8.0**. The voice model is chosen and supplied by the builder.

~~~bash
sudo apt install git cmake ninja-build build-essential curl unzip python3-venv pipewire-bin espeak-ng
voice="$HOME/.local/share/bmo-voice"
mkdir -p "$voice"
git clone --branch v1.8.3 --depth 1 https://github.com/ggml-org/whisper.cpp.git "$voice/whisper"
cmake -S "$voice/whisper" -B "$voice/whisper/build" -G Ninja \
  -DWHISPER_BUILD_TESTS=OFF -DGGML_NATIVE=OFF
cmake --build "$voice/whisper/build" --target whisper-cli -j2
(cd "$voice/whisper" && bash models/download-ggml-model.sh tiny.en)
~~~

This installs push-to-talk transcription. For the wake phrase and automatic follow-ups, add Vosk and the small English model.

~~~bash
mkdir -p "$voice/wake"
python3 -m venv "$voice/wake/.venv"
"$voice/wake/.venv/bin/pip" install 'vosk==0.3.45'
curl --fail --location https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip \
  --output "$voice/wake/vosk-model-small-en-us-0.15.zip"
unzip -n "$voice/wake/vosk-model-small-en-us-0.15.zip" -d "$voice/wake"
~~~

BMO can speak using **eSpeak NG**. To use Piper, install it in its own virtual environment. Put a compatible voice model and its matching configuration at the two paths below. Review the model’s license first.

~~~bash
mkdir -p "$voice/piper"
python3 -m venv "$voice/piper/.venv"
"$voice/piper/.venv/bin/pip" install 'piper-tts==1.8.0'
# Place your chosen model at $voice/piper/bmo.onnx
# Place its matching configuration at $voice/piper/bmo.onnx.json
~~~

Restart BMO after installing. Check the USB mic in **Ask BMO** and see **Bluetooth & audio** for the speaker output. [Whisper upstream](https://github.com/ggml-org/whisper.cpp/tree/v1.8.3) · [Vosk models](https://alphacephei.com/vosk/models) · [Piper voices](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md)

## Spotify

1. Set up [Spotify Soloist](https://github.com/spotify/soloist) with your own eligible Spotify account. Store the Soloist key in **~/.config/bmo/spotify.key** with permissions **600**.
2. Run **python3 scripts/setup-spotify.py**, then **systemctl --user daemon-reload** and **systemctl --user enable --now bmo-spotify.service**.
3. Play from the Spotify app and select **BMO** in the device picker. Use **Music → Playlists** to add shortcuts, or use **Connect library** for playlist and Liked Songs access when Spotify authorizes your account. Library access uses its own developer app details shown in the pairing dialog.

## Lights, iPhone and Windows shortcuts

**Lights → Connect lights** signs in to AiDot once its matching aidot client library and aiohttp are installed in the wake virtual environment. This project's AiDot client was provisioned separately. The base installer does not fetch third-party AiDot client code. Sign into your own account and confirm your lights work in AiDot first.

For **Find iPhone**, prepare a separate environment on the Pi. Apple may ask you to verify your sign-in again.

~~~bash
python3 -m venv "$HOME/.local/share/bmo-find-iphone/.venv"
"$HOME/.local/share/bmo-find-iphone/.venv/bin/pip" install 'pyicloud==2026.11.2'
cd "$HOME/.local/share/bmo-os"
python3 -m bmo.find_iphone
~~~

Sign in privately and select your device. Then use **Home → Find iPhone** to request a sound. For desktop shortcuts, follow [Windows PC pairing](PC-SHORTCUTS.md).
