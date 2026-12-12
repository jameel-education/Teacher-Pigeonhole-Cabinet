import smtplib,ssl,copy,uuid
from pathlib import Path
from datetime import datetime
from PySide6.QtWidgets import *
from PySide6.QtCore import QThread,Signal,Qt,QTimer
from mail_delivery import build_message
from activity import atomic,text_log
class Sender(QThread):
    result=Signal(int,str,str)
    def __init__(self,account,jobs,title,body,reference,db,data,cabinet,activity):
        super().__init__(); self.account=account; self.jobs=jobs; self.title=title; self.body=body; self.ref=reference; self.db=db; self.data=copy.deepcopy(data); self.meta=self.data['classes'][cabinet]['activities'][activity]
    def record(self,s,paths,status,detail=''):
        self.meta['logs'].append(dict(attempt_id=self.attempt_id,time=datetime.now().astimezone().isoformat(timespec='seconds'),student_id=s['id'],name=s['name'],email=s['email'],recipient=s['email'],subject=self.title,files=[Path(p).name for p in paths],status=status,detail=detail)); atomic(self.db,self.data)
    def run(self):
        for i,(s,paths) in enumerate(self.jobs):
            server=None; stage='prepare'; self.attempt_id=uuid.uuid4().hex
            try:
                msg=build_message(self.account[0],s,self.title,self.body,paths,self.ref); msg.replace_header('Subject',self.title)
                server=smtplib.SMTP_SSL('smtp.gmail.com',465,timeout=25,context=ssl.create_default_context()); server.login(*self.account)
                self.record(s,paths,'attempted'); stage='sending'; refused=server.send_message(msg)
                if refused:raise smtplib.SMTPRecipientsRefused(refused)
                self.record(s,paths,'accepted'); self.result.emit(i,'Posted','Accepted by mail server')
            except Exception as e:
                status='uncertain' if stage=='sending' and not isinstance(e,(smtplib.SMTPRecipientsRefused,smtplib.SMTPDataError,smtplib.SMTPSenderRefused)) else 'failed'
                detail=type(e).__name__+': '+str(e)
                try:self.record(s,paths,status,detail)
                except Exception as logerr:
                    self.result.emit(i,'Check sent mail','Log write failed: '+str(logerr)); break
                self.result.emit(i,'Check sent mail' if status=='uncertain' else 'Failed',detail)
            finally:
                if server:
                    try:server.close()
                    except Exception:pass
        self.account=None
class Post(QDialog):
    def __init__(self,parent,sid=None,repost=False):
        super().__init__(parent); self.app=parent; self.sid=sid; self.repost=repost; self.worker=None; self.setWindowTitle('Post Documents'); self.resize(900,550)
        self.cn=parent.classes.currentText(); self.an=parent.sessions.currentText(); self.meta=parent.meta(); self.jobs=[]; self.retry_ids=None
        l=QVBoxLayout(self); l.addWidget(QLabel(f'{self.cn}  /  {self.an}')); f=QFormLayout(); l.addLayout(f); self.title=QLineEdit(self.meta.get('subject',self.an)); f.addRow('Subject',self.title); self.body=QPlainTextEdit(self.meta.get('message','Dear {name},\n\nPlease find your documents attached.\n\nRegards,\nYour teacher')); self.body.setMaximumHeight(110); f.addRow('Message',self.body)
        self.common=[]; b=QPushButton('Add common document (optional)'); b.clicked.connect(self.choose); l.addWidget(b); self.commonlabel=QLabel(''); l.addWidget(self.commonlabel)
        self.table=QTableWidget(0,5); self.table.setHorizontalHeaderLabels(['Student ID','Name','Email','Files','Status']); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); l.addWidget(self.table)
        self.status=QLabel('Ready to post.'); l.addWidget(self.status); row=QHBoxLayout(); l.addLayout(row); self.send=QPushButton('Post'); self.send.clicked.connect(self.start); row.addWidget(self.send); self.retry=QPushButton('Retry Failed'); self.retry.setEnabled(False); self.retry.clicked.connect(self.retry_failed); row.addWidget(self.retry); save=QPushButton('Save Log'); save.clicked.connect(lambda:parent.export_logs({self.an:parent.meta()})); row.addWidget(save); self.closebutton=QPushButton('Close'); self.closebutton.clicked.connect(self.reject); row.addWidget(self.closebutton); self.commonbutton=b; self.savebutton=save
        self.populate()
    def choose(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Common documents'); self.common=paths; self.commonlabel.setText(', '.join(Path(p).name for p in paths)); self.populate()
    def populate(self):
        a=self.app.attachments(); self.jobs=[]
        for s in self.app.current()['students']:
            if not s.get('active',True) or (self.sid is not None and s['id']!=self.sid) or (self.retry_ids is not None and s['id'] not in self.retry_ids):continue
            paths=list(dict.fromkeys(a.get(s['id'],[])+self.common)); status=self.app.hole_status(s,a.get(s['id'],[]))
            if not paths or (not self.repost and status in ('Posted','Check sent mail')):continue
            self.jobs.append((dict(s),paths))
        self.table.setRowCount(len(self.jobs))
        for i,(s,paths) in enumerate(self.jobs):
            for j,v in enumerate([s['id'],s['name'],s['email'],str(len(paths)),'Ready']):self.table.setItem(i,j,QTableWidgetItem(v))
    def retry_failed(self):
        self.retry_ids={self.table.item(i,0).text() for i in range(self.table.rowCount()) if self.table.item(i,4).text() in ('Failed','Ready')}
        self.start()
    def start(self):
        if self.worker is not None:return
        self.populate()
        if not self.jobs or not self.title.text().strip():QMessageBox.information(self,'Post','No eligible documents or subject missing.');return
        if QMessageBox.question(self,'Post documents',f'Send {len(self.jobs)} separate emails from {self.app.account[0]}?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        self.meta['subject']=self.title.text(); self.meta['message']=self.body.toPlainText()
        for student,paths in self.jobs:self.app.attachments()[student['id']]=list(paths)
        self.common=[]; self.commonlabel.clear(); self.app.save(); self.repost=False
        self.worker=Sender(self.app.account,self.jobs,self.title.text(),self.body.toPlainText(),self.meta['id'],self.app.db,self.app.data,self.cn,self.an); self.worker.result.connect(self.update_row); self.worker.finished.connect(self.on_sender_finished)
        for w in (self.send,self.retry,self.closebutton,self.title,self.body,self.commonbutton,self.savebutton):w.setEnabled(False)
        self.status.setText('Posting…'); self.worker.start()
    def update_row(self,i,status,detail):
        from PySide6.QtGui import QColor
        item=self.table.item(i,4); item.setText(status); item.setToolTip(detail); item.setForeground(QColor('#187341' if status=='Posted' else '#b32929'))
    def on_sender_finished(self):
        self.worker.wait(); self.worker.deleteLater(); self.worker=None; self.app.reload(); self.app.refresh(); self.meta=self.app.meta(); self.status.setText('Posting finished — '+str(sum(self.table.item(i,4).text()=='Posted' for i in range(self.table.rowCount())))+' posted; '+str(sum(self.table.item(i,4).text()=='Failed' for i in range(self.table.rowCount())))+' failed. Check individual results.'); self.closebutton.setEnabled(True); self.savebutton.setEnabled(True); self.retry.setEnabled(any(self.table.item(i,4).text() in ('Failed','Ready') for i in range(self.table.rowCount())))
    def reject(self):
        if self.worker is None:super().reject()
    def closeEvent(self,e):
        if self.worker is not None:e.ignore()
        else:super().closeEvent(e)
