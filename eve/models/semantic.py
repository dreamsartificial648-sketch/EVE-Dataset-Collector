from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image


LOGGER = logging.getLogger("eve.models.semantic")


class SemanticScorer:
    """Lazy local CLIP scorer for query and positive/negative references."""

    model_name = "openai/clip-vit-base-patch32"

    def __init__(self, query: str, positive_paths: list[Path], negative_paths: list[Path], device_preference: str = "Auto") -> None:
        try:
            import torch
            from transformers import CLIPModel, CLIPProcessor
        except (ImportError, OSError) as exc:
            raise RuntimeError(
                "The local CLIP backend is not installed. Run install_ai_features.bat once, then restart EVE."
            ) from exc
        self.torch = torch
        if device_preference == "CPU":
            self.device = "cpu"
        elif device_preference == "GPU (CUDA)" and not torch.cuda.is_available():
            raise RuntimeError("GPU processing was selected, but CUDA is not available to PyTorch.")
        else:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        LOGGER.info("Loading %s on %s", self.model_name, self.device)
        try:
            self.processor = CLIPProcessor.from_pretrained(self.model_name)
            self.model = CLIPModel.from_pretrained(self.model_name).to(self.device).eval()
        except Exception as exc:
            raise RuntimeError(
                "EVE could not load the local CLIP model. The first use needs an internet connection to download the model once. "
                f"Details: {exc}"
            ) from exc
        self.query_feature = self._encode_text(query.strip()) if query.strip() else None
        self.positive_feature = self._average_images(positive_paths)
        self.negative_feature = self._average_images(negative_paths)
        if self.query_feature is None and self.positive_feature is None:
            raise RuntimeError("Semantic filtering needs either a search query or at least one positive reference image.")

    def _normalize(self, tensor):
        return tensor / tensor.norm(dim=-1, keepdim=True).clamp(min=1e-8)

    def _encode_text(self, text: str):
        inputs = self.processor(text=[text], return_tensors="pt", padding=True)
        inputs = {key: value.to(self.device) for key, value in inputs.items()}
        with self.torch.inference_mode():
            feature = self.model.get_text_features(**inputs)
        return self._normalize(feature)

    def _encode_image(self, image: Image.Image):
        inputs = self.processor(images=image.convert("RGB"), return_tensors="pt")
        pixel_values = inputs["pixel_values"].to(self.device)
        with self.torch.inference_mode():
            if self.device == "cuda":
                with self.torch.autocast(device_type="cuda", dtype=self.torch.float16):
                    feature = self.model.get_image_features(pixel_values=pixel_values)
            else:
                feature = self.model.get_image_features(pixel_values=pixel_values)
        return self._normalize(feature.float())

    def _average_images(self, paths: list[Path]):
        features = []
        for path in paths:
            try:
                with Image.open(path) as image:
                    features.append(self._encode_image(image))
            except OSError as exc:
                LOGGER.warning("Could not score reference %s: %s", path, exc)
        if not features:
            return None
        return self._normalize(self.torch.stack(features).mean(dim=0))

    @staticmethod
    def _display_score(cosine: float) -> float:
        return max(0.0, min(1.0, 0.5 + cosine))

    def score(self, image: Image.Image) -> dict[str, float | None]:
        image_feature = self._encode_image(image)

        def similarity(reference):
            if reference is None:
                return None
            cosine = float((image_feature @ reference.T).item())
            return self._display_score(cosine)

        query_score = similarity(self.query_feature)
        positive_score = similarity(self.positive_feature)
        negative_score = similarity(self.negative_feature)
        preferred = [value for value in (query_score, positive_score) if value is not None]
        final_score = sum(preferred) / len(preferred)
        if negative_score is not None:
            final_score -= max(0.0, negative_score - 0.5) * 0.8
        return {
            "query_similarity": query_score,
            "positive_similarity": positive_score,
            "negative_similarity": negative_score,
            "final_score": max(0.0, min(1.0, final_score)),
        }

    def close(self) -> None:
        try:
            self.model.to("cpu")
            if self.torch.cuda.is_available():
                self.torch.cuda.empty_cache()
        except Exception:
            pass
