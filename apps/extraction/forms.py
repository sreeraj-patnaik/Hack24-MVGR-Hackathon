from django import forms


class MessageSubmissionForm(forms.Form):
    message_text = forms.CharField(
        label="Opportunity Message",
        widget=forms.Textarea(
            attrs={
                "rows": 12,
                "class": "w-full rounded-lg border border-slate-300 px-3 py-2",
                "placeholder": "Paste internship, job, or hackathon message here...",
            }
        ),
    )
