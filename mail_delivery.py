import mimetypes, hashlib, re
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

def address_ok(a):
    return bool(re.fullmatch(r'[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+',a))

def delivery_key(reference,student):
    return hashlib.sha256((reference+'|'+student['id']+'|'+student['email'].casefold()).encode()).hexdigest()

def build_message(sender, student, title, body, files, reference):
    if not address_ok(sender) or not address_ok(student['email']): raise ValueError('Invalid sender or recipient address')
    msg=EmailMessage(policy=SMTP); msg['From']=sender; msg['To']=student['email']; msg['Subject']=f'[{reference}] {title}'
    msg.set_content(body.replace('{name}',student['name']).replace('{id}',student['id']).replace('{reference}',reference))
    total=0
    for p in files:
        p=Path(p); total+=p.stat().st_size
        if total>18*1024*1024: raise ValueError('Attachments exceed limit of 18 MiB per message')
        typ=mimetypes.guess_type(p.name)[0] or 'application/octet-stream'; major,minor=typ.split('/',1)
        msg.add_attachment(p.read_bytes(),maintype=major,subtype=minor,filename=p.name)
    return msg

