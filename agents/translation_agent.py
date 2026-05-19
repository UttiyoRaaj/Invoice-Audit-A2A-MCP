import os
from config.logger import get_logger
from langdetect import detect_langs
from transformers import logging as transformers_logging
from transformers import MarianMTModel, MarianTokenizer
import torch

transformers_logging.set_verbosity_error()

logger = get_logger("Translator")


class TranslatorAgent:

    def __init__(self):
        self.output_dir = "outputs"
        os.makedirs(self.output_dir, exist_ok=True)

        logger.info("TranslatorAgent initialized")

        # Cache for loaded models (avoid reloading)
        self.models = {}

    # =========================
    # CLEANING
    # =========================
    def remove_garbage(self, text):
        logger.info("Removing garbage from text")

        cleaned_lines = []

        for line in text.split("\n"):
            if "self_ref=" in line:
                continue
            if "BoundingBox" in line:
                continue
            if "CoordOrigin" in line:
                continue

            cleaned_lines.append(line)

        return "\n".join(cleaned_lines)

    def clean_text(self, text):
        logger.info("Cleaning text")
        text = self.remove_garbage(text)
        return text.strip()

    # =========================
    # LANGUAGE
    # =========================
    def detect_languages(self, text: str):
        logger.info("Detecting language")

        try:
            langs = detect_langs(text)
            logger.info(f"Detected languages: {langs}")
            return langs
        except Exception as e:
            logger.warning(f"Language detection failed: {e}")
            return []

    def should_translate(self, langs):
        logger.info("Checking if translation is required")

        for lang in langs:
            if not lang.lang.startswith("en"):
                return True
        return False

    # =========================
    # MODEL LOADING
    # =========================
    def get_model(self, src_lang):
        model_name = f"Helsinki-NLP/opus-mt-{src_lang}-en"

        logger.info(f"Loading model: {model_name}")

        if model_name in self.models:
            logger.info("Using cached model")
            return self.models[model_name]

        try:
            tokenizer = MarianTokenizer.from_pretrained(model_name)
            model = MarianMTModel.from_pretrained(model_name)

            self.models[model_name] = (tokenizer, model)

            logger.info("Model loaded successfully")

            return tokenizer, model

        except Exception:
            logger.warning(f"No direct model for {src_lang}, skipping translation.")
            return None, None

    # =========================
    # CHUNKING
    # =========================
    def chunk_text(self, text, size=500):
        logger.info(f"Chunking text | size={size}")
        return [text[i:i + size] for i in range(0, len(text), size)]

    # =========================
    # TRANSLATION
    # =========================
    def translate_chunk(self, text, src_lang):
        logger.info(f"Translating chunk | lang={src_lang}")

        tokenizer, model = self.get_model(src_lang)

        if not tokenizer or not model:
            logger.warning("Model unavailable, skipping chunk translation")
            return text, 0.0

        inputs = tokenizer([text], return_tensors="pt", padding=True, truncation=True)

        outputs = model.generate(
            **inputs,
            output_scores=True,
            return_dict_in_generate=True
        )

        translated_tokens = outputs.sequences
        scores = outputs.scores

        output = tokenizer.batch_decode(translated_tokens, skip_special_tokens=True)[0]

        token_probs = []
        for score in scores:
            probs = torch.softmax(score, dim=-1)
            token_probs.append(probs.max().item())

        if token_probs:
            confidence = sum(token_probs) / len(token_probs)
        else:
            confidence = 0.0

        logger.info(f"Chunk translated | confidence={round(confidence,4)}")

        return output, round(confidence, 4)

    def translate(self, text, langs):
        logger.info("Starting full translation")

        if not langs:
            logger.warning("No languages detected, skipping translation")
            return text, 0.0

        src_lang = langs[0].lang
        lang_conf = langs[0].prob

        logger.info(f"Source language: {src_lang} | confidence={lang_conf}")

        chunks = self.chunk_text(text)

        translated_chunks = []
        confidences = []

        for chunk in chunks:
            translated, conf = self.translate_chunk(chunk, src_lang)
            translated_chunks.append(translated)
            confidences.append(conf)

        final_text = "\n".join(translated_chunks)

        if confidences:
            model_conf = sum(confidences) / len(confidences)
        else:
            model_conf = 0.0

        final_confidence = (0.7 * model_conf) + (0.3 * lang_conf)

        logger.info(f"Translation completed | final_confidence={round(final_confidence,4)}")

        return final_text, round(final_confidence, 4)

    # =========================
    # MAIN
    # =========================
    def run(self, state):

        logger.info("Translator run started")

        raw_text = state.get("raw_text", "")

        if not raw_text.strip():
            logger.warning("Empty input text")
            state["translated_text"] = ""
            state["translation_confidence"] = 0.0
            return state

        cleaned_text = self.clean_text(raw_text)

        langs = self.detect_languages(cleaned_text)

        if self.should_translate(langs) and (langs and langs[0].prob > 0.6):
            logger.info("Translation required, invoking model")

            translated_text, translation_confidence = self.translate(cleaned_text, langs)

        else:
            logger.info("Text already in English or low confidence")
            translated_text = cleaned_text
            translation_confidence = 1.0

        state["raw_text"] = raw_text
        state["cleaned_text"] = cleaned_text
        state["translated_text"] = translated_text
        state["original_language"] = [language.lang for language in langs]
        state["translation_confidence"] = translation_confidence

        state.pop("tables", None)
        state.pop("translated_tables", None)
        state.pop("extracted_data", None)

        logger.info("Translator run completed")

        return state
