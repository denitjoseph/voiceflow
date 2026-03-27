"""
VoiceFlow — Flask Backend
=========================
Routes
------
GET  /                  → Serve index.html
POST /api/tts           → Text-to-Speech  (gTTS)     → returns MP3 audio
POST /api/stt           → Speech-to-Text  (SpeechRecognition + pydub) → returns JSON {text}
GET  /api/voices        → List of supported language/voice options
GET  /api/stt/status    → Health-check: are STT libraries installed?
"""

from flask import Flask, render_template, request, jsonify, send_file
import io
import os
import tempfile

app = Flask(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# HOME
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')


# ─────────────────────────────────────────────────────────────────────────────
# TEXT TO SPEECH  →  POST /api/tts
# Body (JSON): { "text": "Hello world", "lang": "en" }
# Response: MP3 audio stream  (mimetype audio/mpeg)
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/tts', methods=['POST'])
def text_to_speech():
    """
    Convert text → speech using gTTS and return an MP3 audio stream.
    Falls back to a JSON error if gTTS is not installed so the frontend
    can gracefully switch to the browser Web Speech API.
    """
    try:
        from gtts import gTTS
    except ImportError:
        return jsonify({
            'error': 'gTTS not installed. Run: pip install gTTS',
            'fallback': 'browser'
        }), 501

    data = request.get_json(silent=True) or {}
    text = data.get('text', '').strip()
    lang = data.get('lang', 'en')

    if not text:
        return jsonify({'error': 'No text provided'}), 400

    try:
        tts = gTTS(text=text, lang=lang, slow=False)
        audio_fp = io.BytesIO()
        tts.write_to_fp(audio_fp)
        audio_fp.seek(0)

        return send_file(
            audio_fp,
            mimetype='audio/mpeg',
            as_attachment=False,
            download_name='speech.mp3'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─────────────────────────────────────────────────────────────────────────────
# SPEECH TO TEXT  →  POST /api/stt
# Request: multipart/form-data
#   audio  (file)   — audio blob (webm / ogg / wav / mp3 …)
#   lang   (string) — BCP-47 language code, e.g. "en-US"  (optional)
# Response (JSON): { "text": "transcribed words", "lang": "en-US" }
# ─────────────────────────────────────────────────────────────────────────────
# Whisper model cache — loaded once on first request
_whisper_model = None

# Whisper sometimes hallucinates these strings for silence/noise
_WHISPER_HALLUCINATIONS = {
    '[blank_audio]', '[music]', '[noise]', '[silence]',
    '(music)', '(noise)', '(silence)', '(blank audio)',
    'you', 'thank you.', 'thanks for watching!',
    'subscribe', 'bye', '.', '..', '...'
}

def _is_hallucination(text: str) -> bool:
    """Return True if Whisper returned a known hallucinated/empty string."""
    return text.lower().strip('.,! ') in _WHISPER_HALLUCINATIONS


def _get_whisper_model():
    """Load and cache the Whisper 'small' model (better multilingual support)."""
    global _whisper_model
    if _whisper_model is None:
        import whisper
        print('[STT] Loading Whisper small model (first request only)...')
        _whisper_model = whisper.load_model('small')
        print('[STT] Whisper model ready.')
    return _whisper_model


@app.route('/api/stt', methods=['POST'])
def speech_to_text():
    """
    Convert browser audio → text using OpenAI Whisper (local / offline).
    Steps:
      1. Save raw webm from browser to temp file
      2. Use pydub to decode → normalise → export as 16kHz mono WAV
      3. Pass WAV to Whisper with tuned params to handle quiet mic input
    """
    if 'audio' not in request.files:
        return jsonify({'error': 'No audio file. POST multipart/form-data with key "audio"'}), 400

    audio_file = request.files['audio']
    lang = request.form.get('lang', 'en-US')
    whisper_lang = lang.split('-')[0]   # Whisper uses ISO-639-1: "en", "hi", "fr" …

    tmp_in_path = None
    tmp_wav_path = None
    try:
        from pydub import AudioSegment

        # 1. Save raw webm
        suffix = os.path.splitext(audio_file.filename or 'audio.webm')[1].lower() or '.webm'
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_in:
            audio_file.save(tmp_in.name)
            tmp_in_path = tmp_in.name

        file_size = os.path.getsize(tmp_in_path)
        print(f'[STT] Received {file_size} bytes  lang={whisper_lang}')
        if file_size < 1000:
            return jsonify({'error': 'Audio too short — please record for at least 1 second'}), 400

        # 2. Decode with pydub (Chrome sends webm+opus)
        seg = None
        for kwargs in [dict(format='webm', codec='opus'),
                       dict(format='ogg',  codec='opus'),
                       dict(format='webm'), dict()]:
            try:
                seg = AudioSegment.from_file(tmp_in_path, **kwargs)
                break
            except Exception:
                pass
        if seg is None:
            return jsonify({'error': 'Could not decode audio — unsupported format'}), 400

        print(f'[STT] Decoded  {seg.duration_seconds:.1f}s  {seg.frame_rate}Hz  dBFS={seg.dBFS:.1f}')

        # Convert to mono 16kHz 16-bit PCM
        seg = seg.set_channels(1).set_frame_rate(16000).set_sample_width(2)

        # Normalise to -10 dBFS so Whisper VAD doesn't reject quiet input
        if seg.dBFS != float('-inf'):
            target = -10.0
            seg = seg.apply_gain(target - seg.dBFS)
        print(f'[STT] Normalised  dBFS={seg.dBFS:.1f}')

        # Export normalised WAV
        with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as tmp_wav:
            tmp_wav_path = tmp_wav.name
        seg.export(tmp_wav_path, format='wav', parameters=['-acodec', 'pcm_s16le'])

        # 3. Transcribe with Whisper
        model = _get_whisper_model()
        print('[STT] Transcribing…')
        result = model.transcribe(
            tmp_wav_path,
            language=whisper_lang,
            fp16=False,                    # CPU-safe (no GPU needed)
            temperature=(0.0, 0.2, 0.4),  # auto-retry if low-confidence
            no_speech_threshold=0.3,       # default 0.6 — lower = less aggressive silence filter
            logprob_threshold=-1.5,        # default -1.0 — more permissive
            condition_on_previous_text=False,
        )
        text = (result.get('text') or '').strip()
        print(f'[STT] Raw result: "{text}"')

        # Filter Whisper hallucinations (returned for silence/noise)
        if not text or _is_hallucination(text):
            return jsonify({
                'error': 'No speech detected — try speaking louder or check Windows mic volume',
                'text': ''
            }), 422

        return jsonify({'text': text, 'lang': lang})

    except Exception as e:
        print(f'[STT] Exception: {type(e).__name__}: {e}')
        return jsonify({'error': str(e)}), 500

    finally:
        for path in filter(None, [tmp_in_path, tmp_wav_path]):
            try:
                os.remove(path)
            except OSError:
                pass



# ─────────────────────────────────────────────────────────────────────────────
# VOICES LIST  →  GET /api/voices
# Response (JSON): list of { id, name, lang }
# ─────────────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────
# DEBUG — GET /api/stt/debug   (POST same audio as /api/stt)
# Returns the processed WAV so you can listen and confirm audio has content.
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/stt/debug', methods=['POST'])
def stt_debug():
    """Return the processed WAV file so you can play it back and confirm audio."""
    from pydub import AudioSegment as AS
    if 'audio' not in request.files:
        return jsonify({'error': 'No audio file'}), 400
    audio_file = request.files['audio']
    suffix = os.path.splitext(audio_file.filename or 'audio.webm')[1].lower() or '.webm'
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
        audio_file.save(f.name)
        tmp_in = f.name
    try:
        seg = AS.from_file(tmp_in)
        seg = seg.set_channels(1).set_frame_rate(16000)
        out = io.BytesIO()
        seg.export(out, format='wav')
        out.seek(0)
        print(f'[DEBUG] WAV: {seg.duration_seconds:.1f}s, dBFS={seg.dBFS:.1f}')
        return send_file(out, mimetype='audio/wav', download_name='debug.wav')
    finally:
        try: os.remove(tmp_in)
        except: pass


@app.route('/api/voices', methods=['GET'])
def get_voices():
    """Return the list of languages available for TTS / STT selection."""
    voices = [
        {'id': 'en-US', 'name': 'English (US)',            'lang': 'en-US'},
        {'id': 'en-GB', 'name': 'English (UK)',            'lang': 'en-GB'},
        {'id': 'en-AU', 'name': 'English (Australia)',     'lang': 'en-AU'},
        {'id': 'hi-IN', 'name': 'Hindi',                   'lang': 'hi-IN'},
        {'id': 'ml-IN', 'name': 'Malayalam',               'lang': 'ml-IN'},
        {'id': 'fr-FR', 'name': 'French',                  'lang': 'fr-FR'},
        {'id': 'de-DE', 'name': 'German',                  'lang': 'de-DE'},
        {'id': 'es-ES', 'name': 'Spanish',                 'lang': 'es-ES'},
        {'id': 'it-IT', 'name': 'Italian',                 'lang': 'it-IT'},
        {'id': 'ja-JP', 'name': 'Japanese',                'lang': 'ja-JP'},
        {'id': 'ko-KR', 'name': 'Korean',                  'lang': 'ko-KR'},
        {'id': 'zh-CN', 'name': 'Chinese (Mandarin)',      'lang': 'zh-CN'},
        {'id': 'pt-BR', 'name': 'Portuguese (Brazil)',     'lang': 'pt-BR'},
        {'id': 'ar-SA', 'name': 'Arabic',                  'lang': 'ar-SA'},
    ]
    return jsonify(voices)


# ─────────────────────────────────────────────────────────────────────────────
# STT STATUS  →  GET /api/stt/status
# Response (JSON): { "supported": true/false, "engine": "...", "error": "..." }
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/stt/status', methods=['GET'])
def stt_status():
    """
    Health-check: verify that SpeechRecognition and pydub are installed.
    The frontend can call this on load to decide whether to use the
    backend STT or fall back to the browser Web Speech API.
    """
    try:
        import speech_recognition  # noqa: F401
        from pydub import AudioSegment  # noqa: F401
        return jsonify({
            'supported': True,
            'engine': 'SpeechRecognition + pydub (Google STT)'
        })
    except ImportError as e:
        return jsonify({
            'supported': False,
            'engine': None,
            'error': str(e)
        })


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print("\n" + "=" * 50)
    print("  VoiceFlow — Text ↔ Speech App")
    print("=" * 50)
    print("  TTS route : POST /api/tts")
    print("  STT route : POST /api/stt")
    print("  Voices    : GET  /api/voices")
    print("  STT check : GET  /api/stt/status")
    print("  Running at: http://127.0.0.1:5000")
    print("  Press Ctrl+C to stop")
    print("=" * 50 + "\n")
    app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)
