import smtplib
from email.mime.text import MIMEText
from email.utils import formataddr
from . import config


def send_html(to_email, subject, html, from_name, from_email):
    user = config.env("GMAIL_USER")
    pw = config.env("GMAIL_APP_PASSWORD")
    if not (user and pw):
        raise RuntimeError("GMAIL_USER and GMAIL_APP_PASSWORD required")
    msg = MIMEText(html, "html", "utf-8")
    msg["Subject"] = subject
    msg["From"] = formataddr((from_name, from_email or user))
    msg["To"] = to_email
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
        s.starttls()
        s.login(user, pw)
        s.sendmail(from_email or user, [to_email], msg.as_string())
