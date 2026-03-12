from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from services.notification_service import send_immediate_notifications
from services.opportunity_parser import OpportunityParser
from services.task_queue import enqueue_extraction

from .forms import MessageSubmissionForm


@login_required
def submit_opportunity(request):
    extracted_preview = None

    if request.method == "POST":
        form = MessageSubmissionForm(request.POST)
        if form.is_valid():
            message_text = form.cleaned_data["message_text"]
            enqueue_extraction({"message_preview": message_text[:120]})

            parser = OpportunityParser()
            extracted_preview = parser.parse_message(message_text)
            opportunity = parser.create_opportunity_from_message(message_text, user=request.user)
            send_immediate_notifications(opportunity)

            if opportunity.duplicate_count > 0:
                messages.info(request, "Duplicate detected. Existing opportunity record was updated.")
            else:
                messages.success(request, "Opportunity extracted and stored successfully.")
            return redirect("opportunity_detail", pk=opportunity.pk)
    else:
        form = MessageSubmissionForm()

    return render(
        request,
        "extraction/submit_opportunity.html",
        {"form": form, "extracted_preview": extracted_preview},
    )
