## ADDED Requirements

### Requirement: System uses Demucs API for separation
The system SHALL use `demucs.api.Separator` for audio source separation.

#### Scenario: Initialize separator with default model
- **WHEN** system initializes without `--guitar` flag
- **THEN** `Separator` is created with model `htdemucs`
- **AND** 4 stems are produced: vocals, drums, bass, other

#### Scenario: Initialize separator with 6-stem model
- **WHEN** system initializes with `--guitar` flag
- **THEN** `Separator` is created with model `htdemucs_6s`
- **AND** 6 stems are produced: vocals, drums, bass, other, piano, guitar

#### Scenario: Device configuration
- **WHEN** device is specified as `cuda`
- **THEN** `Separator` initializes with CUDA if available
- **AND** falls back to CPU with warning if CUDA is not available

### Requirement: System saves stems to disk
The system SHALL save each separated stem as an individual audio file.

#### Scenario: Save as WAV
- **WHEN** separation is complete and no `--mp3` flag
- **THEN** each stem is saved using `demucs.api.save_audio` with `.wav` extension
- **AND** files are named `<stem>.wav` (e.g., `vocals.wav`, `drums.wav`)

#### Scenario: Save as MP3
- **WHEN** separation is complete with `--mp3` flag
- **THEN** each stem is saved using `demucs.api.save_audio` with `.mp3` extension
- **AND** files are named `<stem>.mp3`

### Requirement: System loads config defaults
The system SHALL read default values from `config.json` before applying CLI flags.

#### Scenario: Config overrides
- **WHEN** `config.json` specifies `"device": "cuda"`
- **AND** user does not pass `--device` flag
- **THEN** system uses CUDA device

#### Scenario: CLI overrides config
- **WHEN** `config.json` specifies `"output_dir": "./out"`
- **AND** user passes `-o ./custom`
- **THEN** system uses `./custom` as output directory
