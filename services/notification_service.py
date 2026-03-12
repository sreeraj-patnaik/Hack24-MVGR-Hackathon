import os
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from apps.opportunities.models import NotificationLog, Opportunity

try:
    import firebase_admin
    from firebase_admin import credentials, messaging
except ImportError:  # pragma: no cover
    firebase_admin = None
    credentials = None
    messaging = None


def send_immediate_notifications(opportunity):
    _send_for_trigger(opportunity, NotificationLog.TriggerType.IMMEDIATE, allow_repeat=True)


def send_deadline_reminders(reference_date=None):
    today = reference_date or timezone.localdate()
    reminder_map = {
        7: NotificationLog.TriggerType.WEEK_BEFORE,
        3: NotificationLog.TriggerType.THREE_DAYS,
        1: NotificationLog.TriggerType.ONE_DAY,
    }

    results = []
    for delta_days, trigger in reminder_map.items():
        target = today + timedelta(days=delta_days)
        opportunities = Opportunity.objects.filter(deadline=target).exclude(owner__isnull=True)
        for opportunity in opportunities:
            result = _send_for_trigger(opportunity, trigger, allow_repeat=False)
            results.append(result)
    return results


def _send_for_trigger(opportunity, trigger_type, allow_repeat=False):
    user = opportunity.owner
    if not user:
        return {"sent": 0, "reason": "missing_owner"}

    sent_count = 0

    if user.email and (allow_repeat or not _already_sent(opportunity, user, trigger_type, NotificationLog.Channel.EMAIL)):
        subject, body = _build_message(opportunity, trigger_type)
        try:
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
            NotificationLog.objects.create(
                opportunity=opportunity,
                user=user,
                trigger_type=trigger_type,
                channel=NotificationLog.Channel.EMAIL,
                status=NotificationLog.Status.SENT,
            )
            sent_count += 1
        except Exception as exc:  # pragma: no cover
            NotificationLog.objects.create(
                opportunity=opportunity,
                user=user,
                trigger_type=trigger_type,
                channel=NotificationLog.Channel.EMAIL,
                status=NotificationLog.Status.FAILED,
                details=str(exc),
            )

    if allow_repeat or not _already_sent(opportunity, user, trigger_type, NotificationLog.Channel.PUSH):
        ok, detail = _send_push(user, opportunity, trigger_type)
        NotificationLog.objects.create(
            opportunity=opportunity,
            user=user,
            trigger_type=trigger_type,
            channel=NotificationLog.Channel.PUSH,
            status=NotificationLog.Status.SENT if ok else NotificationLog.Status.FAILED,
            details=detail,
        )
        if ok:
            sent_count += 1

    return {"sent": sent_count, "opportunity_id": opportunity.id, "trigger": trigger_type}


def _already_sent(opportunity, user, trigger_type, channel):
    return NotificationLog.objects.filter(
        opportunity=opportunity,
        user=user,
        trigger_type=trigger_type,
        channel=channel,
        status=NotificationLog.Status.SENT,
    ).exists()


def _build_message(opportunity, trigger_type):
    trigger_titles = {
        NotificationLog.TriggerType.IMMEDIATE: "New opportunity added",
        NotificationLog.TriggerType.WEEK_BEFORE: "Deadline in 7 days",
        NotificationLog.TriggerType.THREE_DAYS: "Deadline in 3 days",
        NotificationLog.TriggerType.ONE_DAY: "Deadline in 1 day",
    }
    title = trigger_titles.get(trigger_type, "Opportunity update")
    subject = f"OpportunityHub: {title} - {opportunity.company} {opportunity.role}"
    detail_url = f"{settings.APP_BASE_URL}/opportunity/{opportunity.id}"
    body = (
        f"{title}\n\n"
        f"Company: {opportunity.company}\n"
        f"Role: {opportunity.role}\n"
        f"Deadline: {opportunity.deadline}\n"
        f"Category: {opportunity.get_category_display()}\n"
        f"Application Link: {opportunity.application_link or 'Not provided'}\n\n"
        f"Open in web: {detail_url}\n"
    )
    return subject, body


def _send_push(user, opportunity, trigger_type):
    tokens = list(user.device_tokens.filter(is_active=True).values_list("token", flat=True))
    if not tokens:
        return False, "No active device token"

    if not _init_firebase():
        return False, "Firebase not configured"

    trigger_labels = {
        NotificationLog.TriggerType.IMMEDIATE: "New opportunity parsed",
        NotificationLog.TriggerType.WEEK_BEFORE: "Deadline in 7 days",
        NotificationLog.TriggerType.THREE_DAYS: "Deadline in 3 days",
        NotificationLog.TriggerType.ONE_DAY: "Deadline in 1 day",
    }

    title = trigger_labels.get(trigger_type, "Opportunity alert")
    body = f"{opportunity.company} - {opportunity.role}"

    success = 0
    failures = 0
    for token in tokens:
        try:
            message = messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                data={
                    "opportunity_id": str(opportunity.id),
                    "trigger_type": trigger_type,
                },
                token=token,
            )
            messaging.send(message)
            success += 1
        except Exception:
            failures += 1

    if success > 0:
        return True, f"Push sent to {success} device(s), failed {failures}"
    return False, f"Push failed for all devices ({failures})"


def _init_firebase():
    if firebase_admin is None:
        return False
    if firebase_admin._apps:
        return True

    credentials_path = os.getenv("FIREBASE_CREDENTIALS_PATH", "")
    if not credentials_path or not os.path.exists(credentials_path):
        return False

    cred = credentials.Certificate(credentials_path)
    firebase_admin.initialize_app(cred)
    return True
