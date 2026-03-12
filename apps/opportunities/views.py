from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import OpportunityForm, OpportunityNoteForm
from .models import Opportunity


def _owned_opportunity_or_404(user, pk):
    return get_object_or_404(Opportunity, pk=pk, owner=user)


@login_required
def opportunity_detail(request, pk):
    opportunity = _owned_opportunity_or_404(request.user, pk)
    note_form = OpportunityNoteForm()
    return render(
        request,
        "opportunities/opportunity_detail.html",
        {"opportunity": opportunity, "note_form": note_form},
    )


@login_required
def add_note(request, pk):
    opportunity = _owned_opportunity_or_404(request.user, pk)
    if request.method == "POST":
        form = OpportunityNoteForm(request.POST)
        if form.is_valid():
            note = form.save(commit=False)
            note.opportunity = opportunity
            note.created_by = request.user
            note.save()
            messages.success(request, "Personal note added.")
    return redirect("opportunity_detail", pk=opportunity.pk)


@login_required
def saved_opportunities(request):
    opportunities = Opportunity.objects.filter(owner=request.user, is_saved=True)
    return render(
        request,
        "opportunities/saved_opportunities.html",
        {"opportunities": opportunities},
    )


@login_required
def toggle_saved(request, pk):
    opportunity = _owned_opportunity_or_404(request.user, pk)
    opportunity.is_saved = not opportunity.is_saved
    opportunity.save(update_fields=["is_saved"])
    return redirect(request.META.get("HTTP_REFERER", "dashboard"))


@login_required
def opportunity_create(request):
    if request.method == "POST":
        form = OpportunityForm(request.POST)
        if form.is_valid():
            opportunity = form.save(commit=False)
            opportunity.owner = request.user
            opportunity.save()
            messages.success(request, "Opportunity created.")
            return redirect("opportunity_detail", pk=opportunity.pk)
    else:
        form = OpportunityForm()

    return render(
        request,
        "opportunities/opportunity_form.html",
        {"form": form, "page_title": "Create Opportunity"},
    )


@login_required
def opportunity_update(request, pk):
    opportunity = _owned_opportunity_or_404(request.user, pk)
    if request.method == "POST":
        form = OpportunityForm(request.POST, instance=opportunity)
        if form.is_valid():
            form.save()
            messages.success(request, "Opportunity updated.")
            return redirect("opportunity_detail", pk=opportunity.pk)
    else:
        form = OpportunityForm(instance=opportunity)

    return render(
        request,
        "opportunities/opportunity_form.html",
        {"form": form, "page_title": "Edit Opportunity", "opportunity": opportunity},
    )


@login_required
def opportunity_delete(request, pk):
    opportunity = _owned_opportunity_or_404(request.user, pk)
    if request.method == "POST":
        opportunity.delete()
        messages.success(request, "Opportunity deleted.")
        return redirect("dashboard")

    return render(
        request,
        "opportunities/opportunity_confirm_delete.html",
        {"opportunity": opportunity},
    )
