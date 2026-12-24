"""Email a finalized invoice to the customer, with its PDF attached."""
import logging

from django.conf import settings
from django.core.mail import EmailMessage
from rest_framework.exceptions import APIException, ValidationError

from .models import CompanySettings, Invoice, InvoiceEmail
from .pdf import fmt_money, render_invoice_pdf

logger = logging.getLogger(__name__)


class EmailNotSent(APIException):
    status_code = 502
    default_detail = "The email could not be sent. Check the email (SMTP) settings and try again."
    default_code = "email_not_sent"


def pdf_filename(invoice):
    return (invoice.invoice_number or f"draft-{invoice.pk}").replace("/", "-") + ".pdf"


def build_body(invoice, company, message=""):
    lines = [f"Dear {invoice.billing_name},", ""]
    lines.append(
        f"Please find attached invoice {invoice.invoice_number} dated "
        f"{invoice.invoice_date:%d-%m-%Y} for Rs. {fmt_money(invoice.grand_total)}."
    )
    balance = invoice.balance_due
    if balance > 0:
        due = f", due by {invoice.due_date:%d-%m-%Y}" if invoice.due_date else ""
        lines.append(f"Balance due: Rs. {fmt_money(balance)}{due}.")
    else:
        lines.append("This invoice is fully paid. Thank you.")
    if message.strip():
        lines += ["", message.strip()]
    lines += ["", "Regards,", company.legal_name]
    contact = " | ".join(x for x in (company.phone, company.email) if x)
    if contact:
        lines.append(contact)
    return "\n".join(lines)


def send_invoice_email(invoice, *, to, cc=None, message="", user=None):
    if invoice.status != Invoice.Status.FINALIZED:
        raise ValidationError("Only finalized invoices can be emailed.")
    to = list(dict.fromkeys(a.strip().lower() for a in to if a.strip()))
    cc = [a for a in dict.fromkeys(a.strip().lower() for a in (cc or []) if a.strip()) if a not in to]
    if not to:
        raise ValidationError({"to": "This customer has no email address. Add one to the customer, or enter an address."})

    company = CompanySettings.load()
    email = EmailMessage(
        subject=f"Invoice {invoice.invoice_number} from {company.legal_name}",
        body=build_body(invoice, company, message),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=to,
        cc=cc,
        reply_to=[company.email] if company.email else None,
    )
    email.attach(pdf_filename(invoice), render_invoice_pdf(invoice, company), "application/pdf")
    try:
        email.send(fail_silently=False)
    except Exception:  # SMTP refused, timeout, wrong password, ...
        logger.exception("Sending invoice %s by email failed", invoice.invoice_number)
        raise EmailNotSent()
    return InvoiceEmail.objects.create(invoice=invoice, to=", ".join(to), cc=", ".join(cc), sent_by=user)
