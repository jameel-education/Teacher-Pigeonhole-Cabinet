import json, ssl, smtplib, time
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from mail_delivery import address_ok
SERVICE='JameelEdu.TeacherPigeonholeCabinet.Release'
USER='GmailAccount'

def vault():
    from keyring.backends.Windows import WinVaultKeyring
    return WinVaultKeyring()

def forget():
    v=vault()
    if v.get_password(SERVICE,USER) is not None: v.delete_password(SERVICE,USER)

def saved():
    raw=vault().get_password(SERVICE,USER)
    return tuple(json.loads(raw)) if raw else None

class AuthWorker(QThread):
    result=Signal(str)
    def __init__(self, email,password):
        super().__init__(); self.email=email; self.password=password
    def run(self):
        try:
            with smtplib.SMTP_SSL('smtp.gmail.com',465,timeout=20,context=ssl.create_default_context()) as s:
                s.login(self.email,self.password)
            self.result.emit('ok')
        except smtplib.SMTPAuthenticationError as e:
            self.result.emit('invalid' if e.smtp_code in (534,535) else 'connection')
        except Exception: self.result.emit('connection')
        finally: self.password=''

class Login(QDialog):
    def __init__(self,root,parent=None,auto=True):
        super().__init__(parent); self.setWindowTitle('Teacher Pigeonhole Cabinet — Connect Gmail'); self.resize(460,300); self.root=root; self.state=root/'login_state.json'; self.worker=None; self.credentials=None
        try: self.failures=json.loads(self.state.read_text())
        except (OSError,ValueError): self.failures={'count':0,'until':0}
        l=QVBoxLayout(self); title=QLabel('Teacher Pigeonhole Cabinet'); title.setStyleSheet('font-size:22px;font-weight:bold;color:#65472f'); l.addWidget(title); l.addWidget(QLabel('Designed for Teachers, by a Teacher.'))
        f=QFormLayout(); l.addLayout(f); self.email=QLineEdit(); self.password=QLineEdit(); self.password.setEchoMode(QLineEdit.Password); f.addRow('Email address',self.email); f.addRow('App password',self.password)
        self.remember=QCheckBox('Remember my account securely'); self.remember.setChecked(True); l.addWidget(self.remember)
        self.link=QPushButton('Generate New Google App Password'); self.link.clicked.connect(lambda:QDesktopServices.openUrl(QUrl('https://myaccount.google.com/apppasswords'))); l.addWidget(self.link)
        self.status=QLabel(''); self.status.setWordWrap(True); l.addWidget(self.status); self.connect=QPushButton('Connect and Open Cabinet'); self.connect.clicked.connect(self.start); l.addWidget(self.connect)
        self.clear=QPushButton('Forget saved account'); self.clear.clicked.connect(self.clear_saved); l.addWidget(self.clear)
        self.password.returnPressed.connect(self.start)
        try:
            old=saved()
            if old and auto and self.failures['count']<5:
                self.email.setText(old[0]); self.password.setText(old[1]); from PySide6.QtCore import QTimer; QTimer.singleShot(0,self.start)
        except Exception: self.status.setText('Windows credential storage unavailable. You may connect without remembering.'); self.remember.setChecked(False)
        if self.failures['count']>=5: self.status.setText('App Locked — generate a new Google app password, then try again.')
    def persist(self):
        tmp=self.state.with_suffix('.tmp'); tmp.write_text(json.dumps(self.failures)); tmp.replace(self.state)
    def clear_saved(self):
        try: forget(); self.email.clear(); self.password.clear(); self.status.setText('Saved account forgotten.')
        except Exception: QMessageBox.warning(self,'Account','Could not remove saved credentials.')
    def start(self):
        if self.worker and self.worker.isRunning(): return
        if time.time()<self.failures['until']:
            self.status.setText('App Locked — wait until the 60-second cooldown ends, then retry with your new app password.'); return
        email=self.email.text().strip(); password=''.join(self.password.text().split())
        if not address_ok(email) or not password: self.status.setText('Enter your email address and Google app password.'); return
        self.pending=(email,password); self.set_controls(False); self.status.setText('Connecting securely to Gmail…'); self.worker=AuthWorker(email,password); self.worker.result.connect(self.finished_auth); self.worker.finished.connect(lambda:self.set_controls(True)); self.worker.start()
    def set_controls(self,on):
        for w in (self.email,self.password,self.remember,self.connect,self.clear): w.setEnabled(on)
    def finished_auth(self,result):
        if result=='ok':
            self.failures={'count':0,'until':0}; self.persist()
            try:
                if self.remember.isChecked(): vault().set_password(SERVICE,USER,json.dumps(self.pending))
                else: forget()
            except Exception:
                QMessageBox.warning(self,'Credential storage','Could not update Windows Credential Manager. Check saved credentials in Windows.'); self.pending=None; return
            self.credentials=self.pending; self.pending=None; self.password.clear(); self.worker.wait(); self.accept(); return
        self.pending=None
        if result=='invalid':
            self.failures['count']+=1
            if self.failures['count']>=5:
                self.failures['until']=time.time()+60; self.password.clear(); self.status.setText('App Locked — incorrect credentials. Generate a new Google app password. Retry after 60 seconds.')
            else: self.status.setText(f'Incorrect credentials. {5-self.failures["count"]} attempts remaining.')
            self.persist()
        else: self.status.setText('Connection unavailable or Gmail temporarily refused login. Retry. This does not count as an incorrect password.')
    def reject(self):
        if not self.worker or not self.worker.isRunning(): super().reject()
    def closeEvent(self,e):
        if self.worker and self.worker.isRunning(): e.ignore()
        else: super().closeEvent(e)
