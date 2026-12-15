# The game and the console's sound chip (DSP)

Found 2026-11-21, while making the sound the project's own (D:/acnl-recomp/ACNLRecomp/src/acnl_audio).

- The game talks to the sound chip through the dsp::DSP service. Its wrapper for WriteProcessPipe (command
  0x000D0082) is at 0x3512b0, reached through the thunk at 0x350e94 (channel, buffer, size).
- The thunk has two callers in the whole static code: 0x463fd0 (in 0x463f70) and 0x4649d8 (in 0x46497c). Both
  write 4 bytes to pipe 2, the Audio pipe: the chip's state changes (0 = switch on, 1 = switch off, 2 = wake,
  3 = sleep; 0x4649c0 picks 1 or 3).
- Pipe 3, the Binary pipe of the AAC decoder, is never written: the game has no AAC sound. Its music is streams
  the game's own sound library decodes and hands to the chip's voices as PCM16 / ADPCM buffers.
- The other 0x000D0082 in the code, at 0x487fe0, is a different service's command (it maps a buffer, 0xc02), not
  the sound chip's.
- ReadPipeIfPossible (0x001000C0) is at 0x3512f8, LoadComponent (0x001100C2) near 0x135b8c.
- After switching the chip on, the game reads 15 table addresses from the Audio pipe and from then on only reads
  and writes the tables in the shared memory once per sound frame (160 samples, 32728 Hz): 24 voices' settings,
  the mixers' settings, each voice's position. Layout: acnl_audio/chip/shared_memory.h.
