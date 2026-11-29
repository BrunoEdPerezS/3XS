import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import soundfile as sf
import torch
import lameenc

from demucs.apply import apply_model
from demucs.pretrained import get_model


def load_config(config_path="config.json"):
    try:
        with open(config_path) as f:
            cfg = json.load(f)
        return cfg.get("defaults", {})
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def validate_input(path):
    p = Path(path)
    if not p.exists():
        print(f"Error: file not found: {path}")
        sys.exit(1)
    if p.suffix.lower() not in (".wav", ".mp3"):
        print(f"Error: unsupported format '{p.suffix}'. Use .wav or .mp3")
        sys.exit(1)
    return p


def load_audio(path, samplerate, audio_channels):
    wav, sr = sf.read(path, always_2d=True, dtype="float32")
    wav = torch.from_numpy(wav.T)
    if sr != samplerate:
        from julius import resample_frac
        wav = resample_frac(wav, sr, samplerate)
    if wav.shape[0] < audio_channels:
        wav = wav.repeat(audio_channels, 1)
    elif wav.shape[0] > audio_channels:
        wav = wav[:audio_channels]
    return wav


def main():
    defaults = load_config()

    parser = argparse.ArgumentParser(
        description="stemSEP — wrapper para Demucs que separa stems de audio"
    )
    parser.add_argument("input", help="Archivo .wav o .mp3 a procesar")
    parser.add_argument(
        "-o", "--output",
        default=defaults.get("output_dir", "./outputs"),
        help="Directorio de salida (default: ./outputs)",
    )
    parser.add_argument(
        "--guitar",
        action="store_true",
        help="Usa modelo htdemucs_6s (6 stems: + piano, guitar)",
    )
    parser.add_argument(
        "--extract",
        type=str,
        metavar="STEM",
        help="Extrae solo STEM y su complemento (no_STEM). Requiere --guitar.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Con --extract: guarda también los stems individuales",
    )
    parser.add_argument(
        "--mp3",
        action="store_true",
        help="Exporta stems como MP3 en vez de WAV",
    )
    parser.add_argument(
        "--device",
        default=defaults.get("device", "cpu"),
        choices=["cpu", "cuda"],
        help="Device para inferencia (default: cpu)",
    )
    parser.add_argument(
        "--segment",
        type=int,
        default=defaults.get("segment"),
        help="Tamaño de segmento en segundos (reduce VRAM)",
    )

    args = parser.parse_args()
    input_path = validate_input(args.input)

    model_name = "htdemucs_6s" if args.guitar else "htdemucs"
    output_root = Path(args.output)
    output_root.mkdir(parents=True, exist_ok=True)

    song_name = input_path.stem
    ext = ".mp3" if args.mp3 else ".wav"

    if args.extract and args.extract not in ("vocals", "drums", "bass", "other", "piano", "guitar"):
        print(f"Error: stem inválido '{args.extract}'. Opciones: vocals, drums, bass, other, piano, guitar")
        sys.exit(1)
    if args.extract and not args.guitar and args.extract in ("piano", "guitar"):
        print(f"Error: '{args.extract}' requiere --guitar (modelo htdemucs_6s)")
        sys.exit(1)

    print(f"Separando: {input_path.name} | modelo: {model_name}")
    t_start = time.time()

    print("Cargando modelo...")
    model = get_model(model_name)
    model.to(args.device)
    model.eval()
    t_model = time.time()
    print(f"Modelo cargado en {t_model - t_start:.1f}s")

    print("Cargando audio...")
    wav = load_audio(str(input_path), model.samplerate, model.audio_channels)
    wav = wav.to(args.device)
    duration_s = wav.shape[-1] / model.samplerate

    ref = wav.mean(0)
    wav -= ref.mean()
    wav /= ref.std()

    segment_kwargs = {}
    if args.segment is not None:
        segment_kwargs["segment"] = args.segment

    print(f"Procesando ({duration_s:.1f}s de audio)...")
    with torch.no_grad():
        sources = apply_model(
            model, wav[None], device=args.device,
            shifts=1, split=True, overlap=0.25, progress=True,
            **segment_kwargs
        )[0]

    sources *= ref.std()
    sources += ref.mean()
    t_done = time.time()
    print(f"Separación completada en {t_done - t_model:.1f}s")

    final_dir = output_root / song_name
    original_dir = final_dir / "original"
    final_dir.mkdir(parents=True, exist_ok=True)
    original_dir.mkdir(parents=True, exist_ok=True)

    def save_stem(audio_tensor, name):
        path = final_dir / f"{name}{ext}"
        audio_np = audio_tensor.cpu().numpy().T
        if ext == ".mp3":
            encoder = lameenc.Encoder()
            encoder.set_bit_rate(320)
            encoder.set_in_sample_rate(model.samplerate)
            encoder.set_channels(audio_np.shape[1] if audio_np.ndim > 1 else 1)
            mp3_data = encoder.encode(audio_np.tobytes())
            mp3_data += encoder.flush()
            path.write_bytes(mp3_data)
        else:
            sf.write(str(path), audio_np, model.samplerate)
        return path.name

    stems_saved = []

    if args.extract and not args.all:
        idx = list(model.sources).index(args.extract)
        extracted = sources[idx]
        rest = torch.zeros_like(extracted)
        for i, source in enumerate(sources):
            if i != idx:
                rest += source
        stems_saved.append(save_stem(extracted, args.extract))
        stems_saved.append(save_stem(rest, f"no_{args.extract}"))
    else:
        for source, name in zip(sources, model.sources):
            stems_saved.append(save_stem(source, name))
        if args.extract and args.all:
            idx = list(model.sources).index(args.extract)
            extracted = sources[idx]
            rest = torch.zeros_like(extracted)
            for i, source in enumerate(sources):
                if i != idx:
                    rest += source
            stems_saved.append(save_stem(rest, f"no_{args.extract}"))

    shutil.copy2(str(input_path), str(original_dir / input_path.name))

    print(f"Completado en {t_done - t_start:.1f}s")
    print(f"Stems generados ({len(stems_saved)}): {', '.join(stems_saved)}")
    print(f"Directorio: {final_dir.resolve()}")


if __name__ == "__main__":
    main()
