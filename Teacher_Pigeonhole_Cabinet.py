import sys, json, re, csv, os
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QMimeData, QPoint, QPropertyAnimation, QTimer, QEasingCurve
from PySide6.QtGui import QDrag, QPainter, QColor, QPen, QPolygon, QDesktopServices, QFontMetrics, QIcon, QPalette
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import *

from activity import state, available, text_log, prune_completed, log_rows, atomic
import uuid
VERSION='1.0.0'
ASSETS=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'JameelEdu'/'TeacherPigeonholeCabinet'
ROOT.mkdir(parents=True,exist_ok=True)
DB=ROOT/'cabinet.json'

def matches(path, students):
    stem=Path(path).stem
    return [s['id'] for s in students if re.search(r'(?<![A-Za-z0-9])'+re.escape(s['id'])+r'(?![A-Za-z0-9])',stem)]

class Packet(QWidget):
    def __init__(self, filled=False):
        super().__init__(); self.filled=filled; self.setMinimumHeight(0); self.setAttribute(Qt.WA_TransparentForMouseEvents)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.Antialiasing); scale=min(self.width()/120,self.height()/70); p.translate((self.width()-120*scale)/2,(self.height()-70*scale)/2); p.scale(scale,scale)
        if not self.filled:
            if self.width()<55: return
            p.setPen(QColor('#F7EBD8')); p.drawText(0,0,120,70,Qt.AlignCenter,'↓ Drop here'); return
        p.setPen(QPen(QColor('#aaa69b'),.7)); p.setBrush(QColor('#dddcd5')); p.drawRect(39,4,44,56); p.setBrush(QColor('#fffdf5')); p.drawRect(33,8,44,56)
        p.setPen(QPen(QColor('#999999'),.8))
        for y in range(15,40,5): p.drawLine(39,y,69,y)
        p.setPen(QPen(QColor('#bd2929'),2)); p.drawLine(63,19,67,23); p.drawLine(67,23,76,13)
        p.setBrush(QColor('#c59a5e')); p.setPen(QColor('#a37a48')); p.drawPolygon(QPolygon([QPoint(23,34),QPoint(30,31),QPoint(37,35),QPoint(44,30),QPoint(51,34),QPoint(58,31),QPoint(65,35),QPoint(72,31),QPoint(79,34),QPoint(91,31),QPoint(91,67),QPoint(23,67)])); p.setPen(QColor('#62492d')); p.drawText(23,42,68,18,Qt.AlignCenter,'Assignment')

class FileList(QListWidget):
    def __init__(self):
        super().__init__(); self.setSelectionMode(QAbstractItemView.ExtendedSelection); self.setDragEnabled(True)
    def startDrag(self, actions):
        mime=QMimeData(); mime.setUrls([QUrl.fromLocalFile(i.data(Qt.UserRole)) for i in self.selectedItems()]); drag=QDrag(self); drag.setMimeData(mime); drag.exec(Qt.CopyAction)

class Hole(QFrame):
    def __init__(self, app, student, files, width):
        super().__init__(); self.app=app; self.student=student; self.files=files; self.setAcceptDrops(True); self.setFixedSize(width,max(115,round(width*1.15))); self.setStyleSheet('QFrame {background:#9c744f;border:1px solid #775236;border-radius:3px;} QLabel {border:0;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}')
        l=QVBoxLayout(self); l.setContentsMargins(5,5,5,5); l.setSpacing(4)
        name=QLabel(student['name']+'\n'+student['id']); name.setWordWrap(True); name.setAlignment(Qt.AlignCenter); name.setFixedHeight(max(38,round(width*.36))); name.setFont(self.font()); name.setStyleSheet('QLabel{background:#f0dfbf;color:#392b20;font-weight:bold;font-size:10px;padding:1px;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); l.addWidget(name)
        cavity=QFrame(); cavity.setStyleSheet('QFrame{background:#493629;border:0;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); cl=QVBoxLayout(cavity); cl.setContentsMargins(0,0,0,0); self.packet=Packet(bool(files)); cl.addWidget(self.packet); l.addWidget(cavity,1)
        status=QLabel(app.hole_status(student,files)); status.setAlignment(Qt.AlignCenter); status.setStyleSheet('QLabel{color:#F7EBD8;font-size:10px;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); l.addWidget(status); post=QPushButton('Post'); post.setStyleSheet('QPushButton{padding:1px;font-size:10px;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); post.setEnabled(bool(files) and app.hole_status(student,files).startswith(('Ready','Failed'))); post.clicked.connect(lambda:app.post_all(student['id'])); l.addWidget(post); self.setToolTip(student['name']+'\n'+student['id']+'\n'+student['email']+'\n'+'\n'.join(files)+('\nDocument unavailable. You may have moved, renamed or deleted this document.' if not available(files) else ''))
        if not available(files):
            status.setWordWrap(True); status.setText('Document unavailable' if app.hole_status(student,files)!='Posted' else 'Posted · file missing'); status.setStyleSheet('QLabel{color:#e84242;font-weight:bold;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); status.setToolTip('Document unavailable. You may have moved, renamed or deleted this document.')
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()
    def dropEvent(self,e):
        self.app.drop(self.student['id'],[u.toLocalFile() for u in e.mimeData().urls()]); e.acceptProposedAction()
    def mouseDoubleClickEvent(self,e):
        if self.files and Path(self.files[0]).is_file(): QDesktopServices.openUrl(QUrl.fromLocalFile(self.files[0]))
    def contextMenuEvent(self,e):
        m=QMenu(self); clear=m.addAction('Remove attachments'); locate=m.addAction('Locate unavailable document'); repost=m.addAction('Repost document'); repost.setEnabled(bool(self.files) and self.app.hole_status(self.student,self.files) in ('Posted','Check sent mail')); chosen=m.exec(e.globalPos())
        if chosen==repost:
            from direct_post import Post
            Post(self.app,self.student['id'],True).exec(); self.app.finish_activity(); self.app.refresh()
        elif self.app.sessions.currentText():
            if chosen==clear and self.app.hole_status(self.student,self.files) not in ('Posted','Check sent mail'):self.app.attachments().pop(self.student['id'],None); self.app.save(); self.app.refresh()
            elif chosen==locate:
                for old in list(self.files):
                    if not Path(old).is_file():
                        p,_=QFileDialog.getOpenFileName(self,'Locate '+Path(old).name)
                        if p:
                            if any(p in v for k,v in self.app.attachments().items() if k!=self.student['id']):QMessageBox.warning(self,'Blocked','File is assigned to another student.'); continue
                            self.app.attachments()[self.student['id']][self.files.index(old)]=p
                self.app.save(); self.app.refresh()

class ListHole(Hole):
    def __init__(self, app, student, files, width):
        QFrame.__init__(self)
        self.app=app; self.student=student; self.files=files
        self.setAcceptDrops(True); self.setFixedHeight(64)
        self.setMinimumWidth(0); self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.setStyleSheet('QFrame#listHole{background:#f5ead9;border:1px solid #b38c64;border-radius:3px;} QLabel{border:0;color:#392b20;background:transparent;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}')
        self.setObjectName('listHole')
        l=QHBoxLayout(self); l.setContentsMargins(5,4,9,4); l.setSpacing(9)
        cavity=QFrame(); cavity.setFixedSize(42,56); cavity.setStyleSheet('QFrame{background:#493629;border:3px solid #9c744f;border-radius:2px;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}')
        cl=QVBoxLayout(cavity); cl.setContentsMargins(1,1,1,1)
        self.packet=Packet(bool(files)); cl.addWidget(self.packet); l.addWidget(cavity)
        name=QLabel(student['name']); name.setWordWrap(True); name.setStyleSheet('QLabel{font-weight:bold;font-size:12px;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); name.setMinimumWidth(0); l.addWidget(name,1)
        sid=QLabel(student['id']); sid.setMinimumWidth(80); sid.setAlignment(Qt.AlignCenter); l.addWidget(sid)
        status=QLabel(app.hole_status(student,files)); status.setAlignment(Qt.AlignRight|Qt.AlignVCenter); status.setMinimumWidth(100); l.addWidget(status); post=QPushButton('Post'); post.setEnabled(bool(files) and app.hole_status(student,files).startswith(('Ready','Failed'))); post.clicked.connect(lambda:app.post_all(student['id'])); l.addWidget(post)
        self.setToolTip(student['name']+'\n'+student['id']+'\n'+student['email']+'\n'+'\n'.join(files)+('\nDocument unavailable. You may have moved, renamed or deleted this document.' if not available(files) else ''))
        if not available(files):
            status.setWordWrap(True); status.setText('Document unavailable' if app.hole_status(student,files)!='Posted' else 'Posted · file missing'); status.setStyleSheet('QLabel{color:#e84242;font-weight:bold;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); status.setToolTip('Document unavailable. You may have moved, renamed or deleted this document.')

class Window(QMainWindow):
    def __init__(self, account):
        super().__init__(); self.account=account; self.relogin=False; self.setWindowTitle('Teacher Pigeonhole Cabinet'); self.resize(1200,780); self.db=DB; self.data={'classes':{}}; self.folder=None; self.busy=False
        if DB.exists():
            try:
                self.data=json.loads(DB.read_text(encoding='utf-8'))
                if prune_completed(self.data): atomic(DB,self.data)
            except Exception: QMessageBox.warning(self,'Storage','Could not read saved cabinet data.'); self.data={'classes':{}}
        base=QWidget(); self.setCentralWidget(base); layout=QVBoxLayout(base); layout.setContentsMargins(14,10,14,10)
        top=QHBoxLayout(); layout.addLayout(top); title=QLabel('Teacher Pigeonhole Cabinet'); title.setStyleSheet('QLabel{font-size:23px;font-weight:bold;color:#65472f;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); top.addWidget(title); top.addStretch(); top.addWidget(QLabel('● Connected: '+account[0]))
        toolbar=QHBoxLayout(); layout.addLayout(toolbar); self.tools={}
        for label,key,fn in [('Cabinet','cabinet',self.cabinet_menu),('Manage Students','students',self.manage),('Create Activity','create',self.new_session),('Ongoing Activity','ongoing',lambda:self.choose_activity(False)),('Unfinished Activities','unfinished',lambda:self.choose_activity(True)),('Review Logs','logs',self.history),('Dust Cabinet','dust',self.dust),('Settings','settings',self.settings_menu)]:
            b=QToolButton(); b.setText(label); b.setIcon(self.art(key)); b.setIconSize(QSize(38,38)); b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon); b.setMinimumSize(100,76); b.setToolTip(label); b.clicked.connect(fn); toolbar.addWidget(b); self.tools[key]=b
        toolbar.addStretch(); self.setWindowIcon(QIcon(str(ASSETS/'icons'/'Teacher_Pigeonhole_Cabinet.ico')))
        bar=QHBoxLayout(); layout.addLayout(bar); self.classes=QComboBox(); self.classes.setMinimumWidth(180); bar.addWidget(QLabel('Cabinet')); bar.addWidget(self.classes); self.sessions=QComboBox(); self.sessions.hide(); self.activity_label=QLabel(); bar.addWidget(self.activity_label,1)
        split=QSplitter(); layout.addWidget(split,1); left=QWidget(); ll=QVBoxLayout(left); ll.addWidget(QLabel('Documents')); browse=QPushButton('Browse Folder…'); browse.clicked.connect(self.browse); ll.addWidget(browse); self.path=QLabel('No folder selected'); self.path.setWordWrap(True); ll.addWidget(self.path); self.files=FileList(); ll.addWidget(self.files,1); split.addWidget(left)
        right=QWidget(); rl=QVBoxLayout(right); rbar=QHBoxLayout(); rl.addLayout(rbar); self.search=QLineEdit(); self.search.setPlaceholderText('Search full name or ID'); rbar.addWidget(self.search,1); self.sort=QComboBox(); self.sort.addItems(['Full name','Student ID']); rbar.addWidget(self.sort); self.size=QComboBox(); self.size.addItems(['Small','Large']); self.size.hide(); self.view=QComboBox(); self.view.addItems(['Large Cabinet','Compact Cabinet','List View']); self.view.hide(); self.views=QButtonGroup(self); self.views.setExclusive(True)
        for i,(key,label) in enumerate([('large','Large Cabinet'),('compact','Compact Cabinet'),('list','List View')]):
            b=QToolButton(); b.setIcon(self.art(key)); b.setIconSize(QSize(24,24)); b.setCheckable(True); b.setToolTip(label); self.views.addButton(b,i); rbar.addWidget(b); b.clicked.connect(lambda checked=False,i=i:self.view.setCurrentIndex(i))
        self.scroll=QScrollArea(); self.scroll.setWidgetResizable(True); rl.addWidget(self.scroll); self.cabinet=QWidget(); self.cabinet.setObjectName('cabinetSurface'); self.cabinet.setStyleSheet('QWidget#cabinetSurface{background:#b98c62;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}'); self.grid=QGridLayout(self.cabinet); self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft); self.grid.setSpacing(5); self.scroll.setWidget(self.cabinet); self.scroll.viewport().installEventFilter(self); self.reflow_timer=QTimer(self); self.reflow_timer.setSingleShot(True); self.reflow_timer.timeout.connect(self.reflow); split.addWidget(right); split.setSizes([330,850]); split.setStretchFactor(1,2)
        bottom=QHBoxLayout(); layout.addLayout(bottom); bottom.addStretch(); self.post_button=QPushButton('Post All'); self.post_button.clicked.connect(lambda:self.post_all()); bottom.addWidget(self.post_button)
        self.classes.currentTextChanged.connect(self.class_changed); self.sessions.currentTextChanged.connect(self.refresh); self.search.textChanged.connect(self.refresh); self.sort.currentTextChanged.connect(self.refresh); self.view.currentTextChanged.connect(self.view_changed)
        self.classes.addItems(self.data['classes']); self.class_changed(); self.setStyleSheet('QMainWindow{background:#f5efe5;} QPushButton{padding:7px;} QComboBox,QLineEdit{padding:5px;} QToolButton{background:#fffaf0;border:1px solid #d6c0a2;border-radius:5px;padding:5px;color:#503622;} QToolButton:checked,QToolButton:hover{background:#eacb91;} QToolButton:disabled{color:#999;background:#eee7dd;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}')
    def art(self,key):
        return QIcon(str(Path(__file__).parent/'icons'/(key+'.svg')))
    def cabinet_menu(self):
        if not self.current():self.new_class(); return
        m=QMenu(self); new=m.addAction('New Cabinet'); chosen=m.exec(self.tools['cabinet'].mapToGlobal(QPoint(0,self.tools['cabinet'].height())))
        if chosen==new:self.new_class()
    def settings_menu(self):
        m=QMenu(self); change=m.addAction('Forget / Change Email Account'); help_action=m.addAction('Help'); about=m.addAction('About'); chosen=m.exec(self.tools['settings'].mapToGlobal(QPoint(0,self.tools['settings'].height())))
        if chosen==change:self.forget_account()
        elif chosen==help_action:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/'Help.html')))
        elif chosen==about:self.about()
    def about(self):
        d=QDialog(self); d.setWindowTitle('About'); d.setMinimumWidth(440); l=QVBoxLayout(d)
        icon=QLabel(); icon.setPixmap(QIcon(str(ASSETS/'icons'/'Teacher_Pigeonhole_Cabinet_Brand.png')).pixmap(150,150)); icon.setAlignment(Qt.AlignCenter); l.addWidget(icon)
        for text in ['<h2>Teacher Pigeonhole Cabinet</h2><p>Version 1.0.0</p><p><i>Mark. Drop. Deliver.</i></p>', 'A simple document delivery tool for personalised learning materials, marked assignments and feedback.', '<p>Developed by</p><h3>Mohamed Jameel</h3><p>Faculty of Education<br>The Maldives National University</p>', '<h2>JameelEdu</h2><p><i>Designed for Teachers, by a Teacher.</i></p><p>Free Educational Software</p><p>Copyright © 2026 Mohamed Jameel</p>']:
            label=QLabel(text); label.setAlignment(Qt.AlignCenter); label.setWordWrap(True); l.addWidget(label)
        b=QPushButton('Close'); b.clicked.connect(d.accept); l.addWidget(b); d.exec()
    def choose_activity(self,unfinished):
        c=self.current()
        if not c:return
        names=[n for n in c['sessions'] if bool(c['activities'][n].get('logs'))==unfinished]
        if not names:QMessageBox.information(self,'Activities','No '+('unfinished activities.' if unfinished else 'ongoing activity.'));return
        d=QDialog(self); d.setWindowTitle('Unfinished Activities' if unfinished else 'Ongoing Activity'); d.resize(550,330); l=QVBoxLayout(d); items=QListWidget(); items.addItems(names); items.setCurrentRow(0); l.addWidget(items); bar=QHBoxLayout(); l.addLayout(bar)
        def open_selected():
            if items.currentItem():self.sessions.setCurrentText(items.currentItem().text()); d.accept()
        def delete_selected():
            item=items.currentItem()
            if not item:return
            name=item.text()
            if QMessageBox.question(d,'Delete Activity','Delete this activity? Posting logs and original documents will remain.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            from datetime import datetime
            c['activities'][name]['discontinued']=datetime.now().astimezone().isoformat(timespec='seconds'); del c['sessions'][name]; self.save(); self.sessions.removeItem(self.sessions.findText(name)); items.takeItem(items.currentRow()); self.refresh()
        for label,fn in [('Open Activity',open_selected),('Delete Activity',delete_selected),('Close',d.accept)]:
            btn=QPushButton(label); btn.clicked.connect(fn); bar.addWidget(btn)
        items.itemDoubleClicked.connect(lambda _:open_selected()); d.exec()
    def save(self):
        temp=DB.with_suffix('.tmp'); temp.write_text(json.dumps(self.data,ensure_ascii=False,indent=2),encoding='utf-8'); temp.replace(DB)
    def current(self): return self.data['classes'].get(self.classes.currentText())
    def attachments(self):
        c=self.current(); return c['sessions'].get(self.sessions.currentText(),{}) if c else {}
    def view_changed(self,*args):
        c=self.current()
        if c: c['view']=self.view.currentText(); self.save()
        self.views.button(self.view.currentIndex()).setChecked(True)
        self.refresh()
    def class_changed(self,*args):
        self.sessions.blockSignals(True); self.sessions.clear(); c=self.current(); self.sessions.addItems(c['sessions'] if c else []); self.sessions.blockSignals(False); self.view.blockSignals(True); self.view.setCurrentText((c.get('view','Large Cabinet') if c.get('view')!='Cabinet View' else 'Large Cabinet') if c else 'Large Cabinet'); self.view.blockSignals(False); self.views.button(self.view.currentIndex()).setChecked(True); self.refresh()
    def reload(self):
        self.data=json.loads(DB.read_text(encoding='utf-8'))
    def meta(self):
        return self.current()['activities'][self.sessions.currentText()]
    def new_class(self):
        from student_table import Students
        Students(self,True).exec()
    def new_session(self):
        c=self.current()
        if not c:return
        name,ok=QInputDialog.getText(self,'Create Activity','Activity name:'); name=name.strip()
        if ok and name and not any(x.casefold()==name.casefold() for x in c['activities']):
            if any(not c['activities'][n].get('logs') for n in c['sessions']):
                QMessageBox.information(self,'Ongoing Activity','Finish or delete the ongoing activity before creating another.'); return
            c['sessions'][name]={}; c['activities'][name]={'id':uuid.uuid4().hex,'logs':[]}; self.save(); self.sessions.addItem(name); self.sessions.setCurrentText(name)
        elif ok: QMessageBox.warning(self,'Create Activity','Enter a new, non-empty activity name.')
    def manage(self):
        if self.current():
            from student_table import Students
            Students(self).exec()
    def browse(self):
        p=QFileDialog.getExistingDirectory(self,'Marked assignments');
        if p:self.folder=Path(p); self.path.setText(p); self.refresh()
    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        if hasattr(self,'reflow_timer') and obj is self.scroll.viewport() and event.type()==QEvent.Resize:
            self.reflow_timer.start(100)
        return super().eventFilter(obj,event)
    def reflow(self):
        if not hasattr(self,'grid') or self.busy:return
        self.draw_holes()
    def draw_holes(self):
        while self.grid.count():
            item=self.grid.takeAt(0); w=item.widget()
            if w: w.hide(); w.deleteLater()
        c=self.current(); a=self.attachments(); self.holes={}
        active=[s for s in c['students'] if s.get('active',True)] if c else []
        q=self.search.text().casefold(); visible=[s for s in active if q in (s['name']+' '+s['id']).casefold()]
        if c and self.sessions.currentText() and self.meta().get('logs'):
            visible=[st for st in visible if a.get(st['id']) and state(self.meta(),st['id'])!='Posted']
        visible.sort(key=lambda s:s['name'].casefold() if self.sort.currentIndex()==0 else s['id'])
        list_mode=self.view.currentText()=='List View'
        self.size.setEnabled(not list_mode)
        self.grid.setAlignment(Qt.AlignTop if list_mode else Qt.AlignTop|Qt.AlignLeft)
        self.grid.setColumnStretch(0,1 if list_mode else 0)
        if list_mode:
            for i,st in enumerate(visible):
                h=ListHole(self,st,a.get(st['id'],[]),0); self.holes[st['id']]=h
                self.grid.addWidget(h,i,0)
            return
        available=max(1,self.scroll.viewport().width()-20)
        width=110 if self.view.currentText()=='Compact Cabinet' else 180
        if width is None:
            width=150 if len(active)<=12 else 120 if len(active)<=30 else 90
        # Keep three columns whenever the viewport permits, never stretch cells.
        width=min(width,max(90,available))
        cols=max(1,(available+5)//(width+5))
        for i,st in enumerate(visible):
            h=Hole(self,st,a.get(st['id'],[]),width); self.holes[st['id']]=h
            self.grid.addWidget(h,i//cols,i%cols,Qt.AlignTop|Qt.AlignLeft)
    def refresh(self,*args):
        if not hasattr(self,'grid'):return
        self.draw_holes()
        c=self.current(); an=self.sessions.currentText(); self.activity_label.setText(('Unfinished Activity: ' if c and an and c['activities'][an].get('logs') else 'Ongoing Activity: ')+an if an else 'No active activity'); self.post_button.setEnabled(bool(an)); self.tools['cabinet'].setText('Cabinet' if c else 'New Cabinet');
        for key in ('students','create','ongoing','unfinished','logs'):self.tools[key].setEnabled(bool(c))
        self.tools['dust'].setEnabled(bool(c))
        a=self.attachments(); active=[s for s in c['students'] if s.get('active',True)] if c else []
        self.files.clear(); used={p for paths in a.values() for p in paths}
        if self.folder and self.folder.exists():
            for p in sorted(self.folder.iterdir()):
                if p.is_file() and p.suffix.lower() in {'.pdf','.doc','.docx','.xlsx','.pptx','.txt'}:
                    item=QListWidgetItem(('✓ ' if str(p) in used else '')+p.name); item.setData(Qt.UserRole,str(p)); self.files.addItem(item)
    def drop(self,sid,paths,quiet=False):
        c=self.current(); a=self.attachments()
        if not c or not self.sessions.currentText() or not any(s['id']==sid and s.get('active',True) for s in c['students']):return False
        student=next(s for s in c['students'] if s['id']==sid)
        if self.hole_status(student,a.get(sid,[])) in ('Posted','Check sent mail'):
            if not quiet: QMessageBox.warning(self,'Posting history','Use a new activity for further deliveries to this student.')
            return False
        for p in paths:
            if not Path(p).is_file():return False
            ids=matches(p,c['students']); owners=[k for k,v in a.items() if p in v]
            if any(k!=sid for k in owners):
                if not quiet:QMessageBox.warning(self,'Blocked','Attachment already assigned elsewhere.')
                return False
        a.setdefault(sid,[])
        for p in paths:
            if p not in a[sid]:a[sid].append(p)
        self.save(); self.refresh(); return True
    def auto_drop(self):
        if self.busy or not self.sessions.currentText():return
        c=self.current()
        if not c:return
        a=self.attachments(); jobs=[]; skipped=0; active={s['id'] for s in c['students'] if s.get('active',True)}
        items=self.files.selectedItems() or [self.files.item(i) for i in range(self.files.count())]
        for item in items:
            p=item.data(Qt.UserRole); ids=matches(p,c['students'])
            if len(ids)==1 and ids[0] in active and not any(p in v for v in a.values()):jobs.append((ids[0],p))
            else:skipped+=1
        if not jobs: QMessageBox.information(self,'Auto Drop','No new exact ID matches.'); return
        if QMessageBox.question(self,'Auto Drop',f'Drop {len(jobs)} matched files? {skipped} skipped.')!=QMessageBox.Yes:return
        # Reveal all matched students, including those hidden by a search.
        if self.search.text(): self.search.clear()
        self.busy=True; self.setEnabled(False)
        def next_job():
            if not jobs:
                self.busy=False; self.setEnabled(True); self.refresh(); return
            sid,p=jobs.pop(0)
            item=next((self.files.item(i) for i in range(self.files.count()) if self.files.item(i).data(Qt.UserRole)==p),None)
            h=self.holes.get(sid)
            if item is None or h is None:
                # Do not silently place a file without its visible animation.
                QTimer.singleShot(0,next_job); return
            self.files.scrollToItem(item,QAbstractItemView.PositionAtCenter)
            self.scroll.ensureWidgetVisible(h,8,8)
            # Let both scroll areas settle before computing their viewport coordinates.
            def fly():
                base=self.centralWidget()
                rect=self.files.visualItemRect(item)
                origin=self.files.viewport().mapTo(base,rect.center())
                target=h.packet.mapTo(base,h.packet.rect().center())
                # Animate a miniature document card carrying the actual filename.
                card=QLabel(base); card.setAlignment(Qt.AlignCenter); card.setWordWrap(True)
                card.setStyleSheet('QLabel{background:#fffdf5;border:1px solid #a29b89;border-radius:3px;color:#493629;font-size:10px;font-weight:bold;padding:3px;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;}')
                card.resize(96,72); card.setText('▤\n'+QFontMetrics(card.font()).elidedText(Path(p).name,Qt.ElideMiddle,84)); card.setToolTip(Path(p).name)
                start=origin-QPoint(card.width()//2,card.height()//2)
                end=target-QPoint(card.width()//2,card.height()//2)
                card.move(start); card.show(); card.raise_()
                anim=QPropertyAnimation(card,b'pos',self); anim.setDuration(380); anim.setStartValue(start); anim.setEndValue(end); anim.setEasingCurve(QEasingCurve.InOutCubic)
                def done():
                    card.hide(); card.deleteLater(); self.drop(sid,[p],True); anim.deleteLater(); QTimer.singleShot(25,next_job)
                anim.finished.connect(done); anim.start()
            QTimer.singleShot(30,fly)
        next_job()
    def post_all(self,sid=None):
        if self.busy or not self.current() or not self.sessions.currentText(): return
        from direct_post import Post
        Post(self,sid).exec();
        self.finish_activity()
        self.refresh()
    def finish_activity(self):
        c=self.current(); an=self.sessions.currentText()
        if not c or not an:return
        a=c['sessions'].get(an,{}); meta=c['activities'][an]
        if a and meta.get('logs') and all(state(meta,sid)=='Posted' for sid,paths in a.items() if paths) and any(a.values()):
            del c['sessions'][an]; self.save(); self.sessions.removeItem(self.sessions.findText(an))
    def preview(self):
        c=self.current(); a=self.attachments()
        if not c:return
        lines=[]
        for s in c['students']:
            if a.get(s['id']):lines.append(s['name']+' | '+s['email']+'\n'+'\n'.join(a[s['id']]))
        d=QDialog(self); d.setWindowTitle('Local attachment preview — not email drafts'); d.resize(700,450); l=QVBoxLayout(d); t=QPlainTextEdit('\n\n'.join(lines) or 'No attachments'); t.setReadOnly(True); l.addWidget(t); d.exec()

    def hole_status(self,student,files):
        if not self.sessions.currentText():return 'No activity'
        status=state(self.meta(),student['id'])
        if status in ('Posted','Check sent mail'):return status
        if files and not available(files):return 'Document unavailable'
        return 'Failed' if status=='Failed' and files else (f'Ready · {len(files)} file(s)' if files else 'Empty')
    def forget_account(self):
        from account import forget
        if QMessageBox.question(self,'Forget account','Remove saved credentials and return to login?')!=QMessageBox.Yes:return
        try: forget()
        except Exception: QMessageBox.warning(self,'Account','Could not remove saved credentials.'); return
        self.account=None; self.relogin=True; self.close()
    def dust(self):
        c=self.current()
        if not c:return
        choice=QMessageBox.question(self,'Save Logs','Save all cabinet logs before dusting?',QMessageBox.Yes|QMessageBox.No|QMessageBox.Cancel,QMessageBox.Yes)
        if choice==QMessageBox.Cancel:return
        if choice==QMessageBox.Yes and not self.export_logs(c['activities']):return
        reply=QMessageBox.question(self,'Dust Cabinet','End-of-year housekeeping: permanently clear all activities, file references and logs? Student list will also be cleared. Original files remain. Export logs first using Review Logs.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
        if reply==QMessageBox.Yes:
            name,ok=QInputDialog.getText(self,'Confirm Dust Cabinet','Type cabinet name to confirm:')
            if ok and name==self.classes.currentText():
                del self.data['classes'][self.classes.currentText()]; self.save(); self.classes.removeItem(self.classes.currentIndex()); self.class_changed()
    def template(self):
        p,_=QFileDialog.getSaveFileName(self,'Save student template','students.csv','CSV (*.csv)')
        if p:
            with open(p,'w',encoding='utf-8-sig',newline='') as f: csv.writer(f).writerow(['Student ID','Full Name','Email Address'])
    def export_logs(self,activities):
        p,_=QFileDialog.getSaveFileName(self,'Save Log','posting_log.txt','Text files (*.txt)')
        if p:
            try:
                Path(p).write_text(text_log(self.classes.currentText(),activities),encoding='utf-8'); return True
            except OSError as e:QMessageBox.warning(self,'Save Log',str(e))
        return False
    def history(self):
        c=self.current()
        if not c:return
        d=QDialog(self); d.setWindowTitle('Review Logs'); d.resize(1150,560); l=QVBoxLayout(d); choices=QComboBox(); choices.addItem('All Activities'); choices.addItems(c['activities']); l.addWidget(choices); search=QLineEdit(); search.setPlaceholderText('Search student ID, name, email or activity'); l.addWidget(search); filt=QComboBox(); filt.addItems(['All statuses','Posted','Failed','Check sent mail']); l.addWidget(filt)
        t=QTableWidget(0,7); t.setHorizontalHeaderLabels(['Date / time','Activity','Student ID','Student Name','Email','Files','Status']); t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive); t.horizontalHeader().setStretchLastSection(True); t.setEditTriggers(QAbstractItemView.NoEditTriggers); t.setSelectionBehavior(QAbstractItemView.SelectRows); l.addWidget(t)
        def selected():return c['activities'] if choices.currentIndex()==0 else {choices.currentText():c['activities'][choices.currentText()]}
        def fill(*args):
            rows=[]
            for name,meta in selected().items():
                for r in log_rows(meta):
                    status={'accepted':'Posted','attempted':'Check sent mail','failed':'Failed','uncertain':'Check sent mail'}.get(r['status'],r['status'])
                    if search.text().casefold() in ' '.join([name,r.get('student_id',''),r.get('name',''),r.get('email','')]).casefold() and (filt.currentIndex()==0 or filt.currentText()==status):rows.append((name,r,status))
                if meta.get('discontinued') and filt.currentIndex()==0 and search.text().casefold() in name.casefold():rows.append((name,{'time':meta['discontinued'],'detail':'Activity discontinued by teacher'},'Discontinued'))
            t.setSortingEnabled(False); t.setRowCount(len(rows))
            for i,(name,r,status) in enumerate(rows):
                detail='Documents: '+', '.join(r.get('files',[]))+'\n'+r.get('detail','')
                for j,v in enumerate([r.get('time',''),name,r.get('student_id',''),r.get('name',''),r.get('email',''),str(len(r.get('files',[]))),status]):
                    item=QTableWidgetItem(v); item.setToolTip(detail); t.setItem(i,j,item)
                    if j==6:item.setForeground(QColor('#287d46' if status=='Posted' else '#b42318'))
            t.setSortingEnabled(True)
        choices.currentTextChanged.connect(fill); search.textChanged.connect(fill); filt.currentTextChanged.connect(fill); fill(); bar=QHBoxLayout(); l.addLayout(bar)
        t.cellDoubleClicked.connect(lambda r,col: QMessageBox.information(d,'Posting record',t.item(r,col).toolTip()))
        for label,fn in [('Save Log',lambda:self.export_logs(selected())),('Save All Logs',lambda:self.export_logs(c['activities'])),('Close',d.accept)]:
            btn=QPushButton(label); btn.clicked.connect(fn); bar.addWidget(btn)
        d.exec()

if __name__=='__main__':
    from account import Login
    app=QApplication(sys.argv); app.setApplicationName("Teacher Pigeonhole Cabinet"); app.setApplicationVersion(VERSION); app.setOrganizationName("JameelEdu"); app.setWindowIcon(QIcon(str(ASSETS/"icons"/"Teacher_Pigeonhole_Cabinet.ico"))); app.setQuitOnLastWindowClosed(False)
    app.setStyle('Fusion'); app.setStyleSheet('QWidget{color:#63401f;} QDialog,QMessageBox,QMainWindow{background:#faf6ef;} QLineEdit,QPlainTextEdit,QTextEdit,QTableWidget,QListWidget,QComboBox{background:#ffffff;color:#63401f;selection-background-color:#eacb91;selection-color:#503622;} QPushButton{background:#efe5d5;color:#63401f;border:1px solid #cdb99d;border-radius:4px;padding:6px;} QPushButton:hover{background:#eacb91;} QPushButton:disabled{color:#aaa39a;} QHeaderView::section{background:#efe5d5;color:#63401f;padding:5px;} QToolTip{background-color:#fff4d6;color:#30251b;border:1px solid #705033;padding:5px;font-size:12px;font-weight:normal;} QMenu{background:#faf6ef;color:#63401f;border:1px solid #d8c4a6;} QMenu::item{padding:6px 18px;} QMenu::item:selected{background:#eacb91;color:#503622;} QMenu::item:disabled{color:#aaa39a;}')
    tooltip_palette=QToolTip.palette(); tooltip_palette.setColor(QPalette.ToolTipBase,QColor('#fff4d6')); tooltip_palette.setColor(QPalette.ToolTipText,QColor('#30251b')); QToolTip.setPalette(tooltip_palette)
    from PySide6.QtCore import QLockFile
    lock=QLockFile(str(ROOT/'cabinet.lock')); lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(None,'Already running','Close the other Cabinet window first.'); sys.exit(1)
    if not DB.exists():
        try: atomic(DB,{'classes':{}})
        except OSError as e:
            QMessageBox.critical(None,'Storage error',str(e)); sys.exit(1)
    while True:
        login=Login(ROOT)
        if not login.exec(): break
        w=Window(login.credentials); login.credentials=None; w.show()
        app.setQuitOnLastWindowClosed(True); app.exec(); app.setQuitOnLastWindowClosed(False)
        if not w.relogin: break
    lock.unlock(); sys.exit(0)
