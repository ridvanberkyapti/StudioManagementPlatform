from django import forms


class ComponentExampleForm(forms.Form):
    title = forms.CharField(label="Başlık", max_length=80)
    note = forms.CharField(label="Açıklama", widget=forms.Textarea(attrs={"rows": 2}), required=False)
    due = forms.DateField(label="Tarih", widget=forms.DateInput(attrs={"type": "date"}), required=False)
    layout = forms.ChoiceField(label="Düzen", choices=[("compact", "Kompakt"), ("standard", "Standart")])
    format = forms.ChoiceField(label="Dosya biçimi", choices=[("csv", "CSV"), ("pdf", "PDF")],
                               widget=forms.RadioSelect)
    include_date = forms.BooleanField(label="Tarihi göster", required=False)
