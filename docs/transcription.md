# Speech transcription (Whisper)

Each persona reads what was said near every moment of the ad (`core/gaze.py speech_near`), so a wrong
transcript puts words in the panel's ears. The worker transcribes with faster-whisper on CPU
(`core/analyze_video.py transcribe`).

## Change (2026-12-01): `base` → `large-v3-turbo`, beam 5

`base` with greedy decoding garbled Japanese ad copy, above all product names. Same audio, same decode,
four public samples:

| Ad | `base`, beam 1 (before) | `large-v3-turbo`, beam 5 (now) |
|---|---|---|
| Pandoland | 大大な世界を**農ん**でいるおける / 雲に**追われた**世界 / 自由に**掛けめくる** | **広大**な世界を**のんびり冒険** / 雲に**覆われた**世界 / 自由に**駆け巡ろう** |
| Anpotato | 美味しい**満習**が食べたい / **水とボット**を取れてい / わがさいのホントの**アンパテト** | おいしい**まんじゅう**が食べたい / スイートパテトも食べたい / わがさいも本舗の**あんポテト** |
| FlashAir | それ**フラッシュ絵**でしょ / だったら**仕上**して | それ**フラッシュエア**でしょ / だったら**シェア**して / 東芝リーディングイノベーション |
| Sienta (143 s) | **ケートラック** / **間逆** / 子供の**長いこと** | **軽トラック** / **真逆** / 子供の**習い事** |

Turbo still slips on rare names (わ**が**さいも, スイート**パ**テト) but keeps the meaning. `base` dropped the
FlashAir end line entirely.

Speed, int8 on CPU (Apple M4): turbo takes about real time on 2 threads (29 s for a 30 s ad, 122 s for
143 s), against about 1 s for `base`. The worker has 2 threads (`OMP_NUM_THREADS`), so a test runs
roughly half a minute to two minutes longer. The model (about 1.6 GB) is baked into the worker snapshot.

## No `initial_prompt`

Passing the test's name and ad note as `initial_prompt` fixed a few names (わかさいもほんぽ, スイートポテト),
but the note is often in English, and for the Sienta film it made Whisper translate the whole Japanese
interview into English. Do not add a prompt unless it is in the ad's own language.

## Reproduce

`WHISPER_MODEL` overrides the model name (for example `base` to compare). The comparison above ran the
production `transcribe()` settings on each sample's stored `media.bin` (the 480p AAC proxy).
