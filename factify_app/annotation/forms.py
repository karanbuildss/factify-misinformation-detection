from django import forms
from .models import InformationLabel


class InformationLabelForm(forms.ModelForm):
    class Meta:
        model = InformationLabel
        fields = [
            "label",
            "confidence",
            "annotator_type",
            "annotator_name",
            "annotation_method",
            "annotation_notes",
        ]

        widgets = {
            "annotation_notes": forms.Textarea(attrs={"rows": 4}),
        }
