## 1. Setup

- [ ] 1.1 Write `requirements.txt` with `demucs[mp3]`
- [ ] 1.2 Update `config.json` with default values (output_dir, model, device, segment)
- [ ] 1.3 Create `output/.gitkeep` so output dir exists in repo

## 2. CLI Parser

- [ ] 2.1 Implement argument parser with `argparse`: positional `input`, flags `-o`/`--output`, `--guitar`, `--mp3`, `--device`, `--segment`
- [ ] 2.2 Add input validation: check file exists, check extension is `.wav` or `.mp3`
- [ ] 2.3 Load defaults from `config.json` and merge with CLI flags (CLI wins)

## 3. Core Separation Logic

- [ ] 3.1 Initialize `demucs.api.Separator` with model (`htdemucs` or `htdemucs_6s`) and device
- [ ] 3.2 Call `separate_audio_file()` and capture output
- [ ] 3.3 Save each stem using `demucs.api.save_audio()` in output dir (WAV by default, MP3 with `--mp3`)
- [ ] 3.4 Print progress feedback and summary (duration, stems list, output path)

## 4. Integration & Polish

- [ ] 4.1 Wire everything together in `main()` under `if __name__ == "__main__"`
- [ ] 4.2 Handle errors gracefully (Demucs errors, file errors, CUDA errors)
- [ ] 4.3 Update `README.md` with usage examples, prerequisites, and installation

## 5. Tests

- [ ] 5.1 Write `tests/test_stemsep.py` with tests for argument parsing
- [ ] 5.2 Write tests for input validation (bad format, missing file)
- [ ] 5.3 Write tests for config loading and CLI flag precedence
