"""إرسال التقارير بالبريد عبر SMTP. لا يُحفظ بريد المستلم، ولا يُرسل نص حر من الزوار حتى لا تُستغل المنصة في الإزعاج."""
import re
import smtplib
import ssl
from email.message import EmailMessage

from engine import store

DAILY_LIMIT = 200
EMAIL = re.compile(r"[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}")
NEEDED = ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD")


class MailError(RuntimeError):
    """رسالة آمنة للعرض بلا تفاصيل الخادم."""


def valid(address) -> bool:
    return isinstance(address, str) and EMAIL.fullmatch(address.strip()) is not None


def settings(read) -> dict | None:
    """إعدادات البريد من الأسرار، أو None إن لم تكتمل."""
    found = {name: read(name) for name in NEEDED}
    if not all(found.values()):
        return None
    port = read("SMTP_PORT") or "587"
    return {**found, "port": int(port) if port.isdigit() else 587, "sender": read("SMTP_FROM") or found["SMTP_USER"]}


def send(options: dict | None, to: str, subject: str, text: str, attachments: list, connect=None) -> None:
    """attachments: [(اسم الملف, محتوى HTML)]."""
    if not options:
        raise MailError("البريد غير مفعّل بعد.")
    if not valid(to):
        raise MailError("اكتب بريدًا إلكترونيًا صحيحًا.")
    if not store.mail_allowed(DAILY_LIMIT):
        raise MailError("بلغنا حد الرسائل اليومي. نزّل التقرير أو جرّب غدًا.")
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = options["sender"], to.strip(), " ".join(subject.split())
    message.set_content(text)
    for name, html in attachments:
        message.add_attachment(html.encode("utf-8"), maintype="text", subtype="html", filename=name)
    try:
        with (connect or _connect)(options) as server:
            server.login(options["SMTP_USER"], options["SMTP_PASSWORD"])
            server.send_message(message)
    except (smtplib.SMTPException, OSError):
        raise MailError("تعذر إرسال الرسالة. جرّب لاحقًا أو نزّل التقرير.") from None


def _connect(options: dict):
    context = ssl.create_default_context()
    if options["port"] == 465:
        return smtplib.SMTP_SSL(options["SMTP_HOST"], 465, timeout=15, context=context)
    server = smtplib.SMTP(options["SMTP_HOST"], options["port"], timeout=15)
    try:
        server.starttls(context=context)  # لا نرسل كلمة المرور بلا تشفير
    except Exception:
        server.close()
        raise
    return server
