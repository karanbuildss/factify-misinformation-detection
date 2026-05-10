import os

import torch
from django.conf import settings
from django.core.management.base import BaseCommand
from transformers import BertForSequenceClassification, BertTokenizerFast


class Command(BaseCommand):
    help = "Predict misinformation label for a text using the saved Factify BERT model"

    def add_arguments(self, parser):
        parser.add_argument("text", type=str)

    def handle(self, *args, **options):
        text = options["text"]

        model_dir = os.path.join(
            settings.BASE_DIR,
            "mlmodel",
            "saved_models",
            "bert_factify",
        )

        if not os.path.exists(model_dir):
            self.stderr.write("Saved BERT model not found. Train the model first.")
            return

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        tokenizer = BertTokenizerFast.from_pretrained(model_dir)
        model = BertForSequenceClassification.from_pretrained(model_dir)
        model.to(device)
        model.eval()

        encoding = tokenizer(
            text,
            truncation=True,
            padding="max_length",
            max_length=128,
            return_tensors="pt",
        )

        input_ids = encoding["input_ids"].to(device)
        attention_mask = encoding["attention_mask"].to(device)

        with torch.no_grad():
            outputs = model(
                input_ids=input_ids,
                attention_mask=attention_mask,
            )

            probabilities = torch.softmax(outputs.logits, dim=1)
            predicted_id = torch.argmax(probabilities, dim=1).item()
            confidence = probabilities[0][predicted_id].item()

        id_to_label = {
            0: "accurate",
            1: "misinformation",
        }

        label = id_to_label[predicted_id]

        self.stdout.write(f"Text: {text}")
        self.stdout.write(f"Prediction: {label}")
        self.stdout.write(f"Confidence: {confidence:.4f}")
        self.stdout.write("")
        self.stdout.write("Class probabilities:")
        self.stdout.write(f"accurate: {probabilities[0][0].item():.4f}")
        self.stdout.write(f"misinformation: {probabilities[0][1].item():.4f}")
