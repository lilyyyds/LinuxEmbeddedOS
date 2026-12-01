"""Experimental single-line English handwriting OCR. No cloud inference."""
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
MODEL = "microsoft/trocr-small-handwritten"
# Pin the model card's config and Hugging Face's safetensors conversion.
# Explicit revisions avoid the auto-conversion API lookup on every offline load.
CONFIG_REVISION = "b4648cfa171985a6745f37ddd637e98c0da958ac"
WEIGHTS_REVISION = "8cb4cfdbd0f9863f3e8e62f7563321c2f0282c56"


def distance(a, b):
    """Levenshtein distance for characters or word sequences."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(new[-1] + 1, row[j] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def score(reference, prediction):
    # Normalize whitespace only. Preserve case and punctuation for primary metrics.
    ref, pred = " ".join(reference.split()), " ".join(prediction.split())
    if not ref:
        raise ValueError("Enter the correct text before calculating accuracy.")
    errors = distance(ref, pred)
    words = ref.split()
    word_errors = distance(words, pred.split())
    return dict(reference=ref, exact_match=ref == pred,
                case_insensitive_match=ref.casefold() == pred.casefold(),
                character_errors=errors, reference_characters=len(ref),
                cer=errors / len(ref), word_errors=word_errors,
                reference_words=len(words), wer=word_errors / len(words))


def prepare(image, box=None, rotation=0, mode="Original"):
    from PIL import ImageOps
    image = ImageOps.exif_transpose(image).convert("RGB")
    if rotation:
        image = image.rotate(rotation, expand=True, fillcolor="white")
    if box is not None:
        left, top, right, bottom = box
        if not (0 <= left < right <= image.width and 0 <= top < bottom <= image.height):
            raise ValueError("Crop must have positive width and height inside the image.")
        image = image.crop(box)
    if mode == "Grayscale + contrast":
        image = ImageOps.autocontrast(ImageOps.grayscale(image)).convert("RGB")
    elif mode == "Black / white":
        image = ImageOps.autocontrast(ImageOps.grayscale(image)).point(
            lambda x: 255 if x > 160 else 0).convert("RGB")
    return image


class Recognizer:
    def __init__(self, device="cpu"):
        import torch
        from transformers import (TrOCRProcessor, VisionEncoderDecoderModel,
                                  VisionEncoderDecoderConfig, GenerationConfig)
        from huggingface_hub import hf_hub_download, try_to_load_from_cache
        if device == "mps" and not torch.backends.mps.is_available():
            raise ValueError("Apple GPU (MPS) is unavailable; select CPU.")
        self.device = device
        start = time.perf_counter()
        required = ["config.json", "preprocessor_config.json", "tokenizer_config.json",
                    "special_tokens_map.json", "sentencepiece.bpe.model", "generation_config.json"]
        cached = [try_to_load_from_cache(MODEL, name, revision=CONFIG_REVISION)
                  for name in required]
        cached.append(try_to_load_from_cache(MODEL, "model.safetensors", revision=WEIGHTS_REVISION))
        local = all(isinstance(path, str) and Path(path).is_file() for path in cached)
        self.processor = TrOCRProcessor.from_pretrained(
            MODEL, revision=CONFIG_REVISION, use_fast=False, local_files_only=local)
        config = VisionEncoderDecoderConfig.from_pretrained(
            MODEL, revision=CONFIG_REVISION, local_files_only=local)
        weights = hf_hub_download(MODEL, "model.safetensors", revision=WEIGHTS_REVISION,
                                  local_files_only=local)
        self.model = VisionEncoderDecoderModel.from_pretrained(
            str(Path(weights).parent), config=config,
            use_safetensors=True).to(device).eval()
        self.model.generation_config = GenerationConfig.from_pretrained(
            MODEL, revision=CONFIG_REVISION, local_files_only=local)
        self.load_seconds = time.perf_counter() - start

    def recognize(self, image):
        import torch
        if self.device == "mps":
            torch.mps.synchronize()
        start = time.perf_counter()
        with torch.inference_mode():
            pixels = self.processor(images=image, return_tensors="pt").pixel_values.to(self.device)
            ids = self.model.generate(pixels, max_new_tokens=128, num_beams=1)
            text = self.processor.batch_decode(ids, skip_special_tokens=True)[0].strip()
        if self.device == "mps":
            torch.mps.synchronize()
        return dict(prediction=text, seconds=time.perf_counter() - start,
                    model=MODEL, weights_revision=WEIGHTS_REVISION, device=self.device,
                    token_limit_reached=ids.shape[-1] >= 129)


if __name__ == "__main__":
    import argparse
    import json
    from PIL import Image
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="One cropped line, JPG or PNG")
    parser.add_argument("--reference", help="Known correct text")
    parser.add_argument("--device", choices=["cpu", "mps"], default="cpu")
    args = parser.parse_args()
    recognizer = Recognizer(args.device)
    with Image.open(args.image) as source:
        result = recognizer.recognize(prepare(source))
    result["load_seconds"] = recognizer.load_seconds
    if args.reference is not None:
        result.update(score(args.reference, result["prediction"]))
    print(json.dumps(result, indent=2))
