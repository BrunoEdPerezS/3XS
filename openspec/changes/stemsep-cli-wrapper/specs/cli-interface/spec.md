## ADDED Requirements

### Requirement: CLI accepts audio file and separates stems
The system SHALL accept a single audio file path (`.wav` or `.mp3`) and separate it into its component stems.

#### Scenario: Basic separation with WAV input
- **WHEN** user runs `python stemsep.py entrada.wav`
- **THEN** system separates into 4 stems (vocals, drums, bass, other)
- **AND** saves each stem as a WAV file in `./output/entrada/`

#### Scenario: Separation with MP3 input
- **WHEN** user runs `python stemsep.py entrada.mp3`
- **THEN** system separates the audio into stems
- **AND** saves each stem as a WAV file

#### Scenario: Invalid file format
- **WHEN** user runs `python stemsep.py entrada.flac`
- **THEN** system prints error message "Unsupported format. Use .wav or .mp3"
- **AND** exits with non-zero code

#### Scenario: Non-existent file
- **WHEN** user runs `python stemsep.py inexistente.wav`
- **THEN** system prints error message "File not found"
- **AND** exits with non-zero code

### Requirement: CLI supports optional flags
The system SHALL support flags to customize separation behavior.

#### Scenario: Custom output directory
- **WHEN** user runs `python stemsep.py entrada.wav -o ./mis-stems`
- **THEN** stems are saved in `./mis-stems/entrada/`

#### Scenario: 6-stem model with guitar
- **WHEN** user runs `python stemsep.py entrada.wav --guitar`
- **THEN** system uses `htdemucs_6s` model
- **AND** produces 6 stems: vocals, drums, bass, other, piano, guitar

#### Scenario: Export as MP3
- **WHEN** user runs `python stemsep.py entrada.wav --mp3`
- **THEN** stems are saved as `.mp3` files instead of `.wav`

#### Scenario: GPU acceleration
- **WHEN** user runs `python stemsep.py entrada.wav --device cuda`
- **THEN** system uses CUDA for inference (if available)
- **AND** falls back to CPU with warning if CUDA unavailable

#### Scenario: Custom segment size
- **WHEN** user runs `python stemsep.py entrada.wav --segment 10`
- **THEN** system uses segment size of 10 seconds to reduce VRAM usage

### Requirement: CLI shows progress and summary
The system SHALL provide user feedback during and after separation.

#### Scenario: Progress during separation
- **WHEN** user runs stem separation
- **THEN** system shows progress indication during processing

#### Scenario: Summary after completion
- **WHEN** separation finishes successfully
- **THEN** system prints duration of the audio, list of generated stems, and output path
