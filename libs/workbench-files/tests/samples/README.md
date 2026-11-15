# samples

Real files, as small as their encoders make them, for the checks to read. Binary, never edited.

| File                               | What it is                                                              | Made with                                               |
| ---------------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------- |
| `dot.png` `.jpg` `.webp` `.gif`    | a 2 x 2 red picture                                                     | Pillow, `Image.new("RGB", (2, 2)).save(...)`            |
| `dot.bmp`                          | the same, as a kind no ready-made declaration covers                    | Pillow                                                  |
| `tone.wav`                         | 0.05 s of a 440 Hz tone, 8 kHz mono 16-bit                              | the standard library's `wave`                           |
| `tone.ogg`                         | the tone as Ogg Vorbis                                                  | PyAV, `vorbis`                                          |
| `tone.flac`                        | the tone as FLAC                                                        | PyAV, `flac`                                            |
| `tone.mp3`                         | the tone as an mp3 with an ID3v2 tag, as most encoders write one        | PyAV, `libmp3lame`                                      |
| `bare.mp3`                         | the same with no ID3 tag and no Xing frame: it starts with a bare frame | PyAV, `libmp3lame`, `id3v2_version=0`, `write_xing=0`   |
| `clip.mp4`                         | two 16 x 16 frames, H.264                                               | PyAV, `libx264`                                         |
| `clip.webm`                        | two 16 x 16 frames, VP8                                                 | PyAV, `libvpx`                                          |
