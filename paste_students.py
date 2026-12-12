import csv, io, re

ALIASES = {'id': {'student id','id','student number','registration number'}, 'name': {'full name','student name','name'}, 'email': {'email address','email','student email','e-mail'}}

def parse_clipboard(text):
    rows = [r for r in csv.reader(io.StringIO(text), delimiter='\t') if any(c.strip() for c in r)]
    if not rows:
        raise ValueError('Copy the three student columns from Excel first.')
    header = [' '.join(c.strip().casefold().split()) for c in rows[0]]
    mapping = [next((i for i, c in enumerate(header) if c in ALIASES[k]), None) for k in ('id','name','email')]
    if all(i is not None for i in mapping):
        rows = rows[1:]
    else:
        if any(i is not None for i in mapping):
            raise ValueError('Header must identify Student ID, Full Name and Email Address.')
        if any(len(r) != 3 for r in rows):
            raise ValueError('Copy exactly three columns: Student ID, Full Name, Email Address.')
        mapping = [0,1,2]
    return [[r[i].strip() if i < len(r) else '' for i in mapping] for r in rows]

def validate_rows(rows, existing):
    ids = {s['id'].casefold() for s in existing}
    emails = {s['email'].casefold() for s in existing}
    errors, students = {}, []
    for i, row in enumerate(rows):
        sid,name,email = (v.strip() for v in row)
        if not any((sid,name,email)): continue
        issues=[]
        if not re.fullmatch(r'[A-Za-z0-9]+',sid): issues.append('Missing or invalid student ID (letters and digits only)')
        if not name: issues.append('Missing name')
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): issues.append('Missing or invalid email')
        if sid and sid.casefold() in ids: issues.append('Duplicate student ID')
        if email and email.casefold() in emails: issues.append('Duplicate email address')
        if issues: errors[i]='; '.join(issues)
        else:
            ids.add(sid.casefold()); emails.add(email.casefold())
            students.append(dict(id=sid,name=name,email=email,active=True))
    return students,errors

from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QTableWidget,QTableWidgetItem,QHeaderView,QPushButton,QDialogButtonBox,QApplication,QMessageBox)
from PySide6.QtGui import QKeySequence,QShortcut,QColor,QBrush

class PasteStudentsDialog(QDialog):
    def __init__(self,parent):
        super().__init__(parent); self.app=parent; self.setWindowTitle('Paste student list from Excel'); self.resize(850,530)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel('Copy three Excel columns: Student ID | Full Name | Email Address. Headers are optional.'))
        layout.addWidget(QLabel('Paste using Ctrl+V or the button below. Review and edit the cells before saving.'))
        self.name=QLineEdit(parent.classes.currentText()); self.name.setPlaceholderText('Enter new or existing class name'); layout.addWidget(QLabel('Class / Cabinet name')); layout.addWidget(self.name)
        self.table=QTableWidget(10,3); self.table.setHorizontalHeaderLabels(['Student ID','Full Name','Email Address']); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); layout.addWidget(self.table)
        bar=QHBoxLayout(); layout.addLayout(bar)
        for label,fn in [('Paste from Excel',self.paste),('Add 10 rows',lambda:self.table.setRowCount(self.table.rowCount()+10)),('Clear table',self.clear)]:
            b=QPushButton(label); b.clicked.connect(fn); bar.addWidget(b)
        bar.addStretch(); self.shortcut=QShortcut(QKeySequence.Paste,self.table); self.shortcut.activated.connect(self.paste)
        self.status=QLabel(''); self.status.setWordWrap(True); layout.addWidget(self.status)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); buttons.button(QDialogButtonBox.Save).setText('Validate and Save Students'); buttons.accepted.connect(self.commit); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
    def clear(self):
        self.table.clearContents(); self.table.setRowCount(10); self.status.clear()
    def paste(self):
        try: rows=parse_clipboard(QApplication.clipboard().text())
        except (ValueError,csv.Error) as e: QMessageBox.warning(self,'Paste student list',str(e)); return
        if not rows: QMessageBox.information(self,'Paste student list','No student rows found.'); return
        if any(self.table.item(r,c) and self.table.item(r,c).text().strip() for r in range(self.table.rowCount()) for c in range(3)):
            if QMessageBox.question(self,'Replace table','Replace the current table with the copied list?') != QMessageBox.Yes: return
        self.clear(); self.table.setRowCount(max(10,len(rows)))
        for r,row in enumerate(rows):
            for c,value in enumerate(row): self.table.setItem(r,c,QTableWidgetItem(value))
        self.status.setText(f'{len(rows)} rows pasted. Check the details before saving.')
    def commit(self):
        name=self.name.text().strip()
        if not name: QMessageBox.warning(self,'Class name','Enter a class name.'); return
        classes=self.app.data['classes']; name=next((n for n in classes if n.casefold()==name.casefold()),name)
        rows=[[self.table.item(r,c).text() if self.table.item(r,c) else '' for c in range(3)] for r in range(self.table.rowCount())]
        pending,errors=validate_rows(rows,classes.get(name,{}).get('students',[]))
        for r,row in enumerate(rows):
            for c in range(3):
                item=self.table.item(r,c)
                if item is None and r in errors: item=QTableWidgetItem(''); self.table.setItem(r,c,item)
                if item: item.setBackground(QBrush(QColor('#ffd9d9')) if r in errors else QBrush()); item.setToolTip(errors.get(r,''))
        if errors:
            self.status.setText(f'{len(errors)} invalid rows. Correct the highlighted rows before saving.'); QMessageBox.warning(self,'Check student list','\n'.join(f'Row {i+1}: {e}' for i,e in list(errors.items())[:12])); self.table.scrollToItem(self.table.item(next(iter(errors)),0)); return
        if not pending: QMessageBox.information(self,'Student list','Enter at least one student.'); return
        if QMessageBox.question(self,'Confirm student list',f'Add {len(pending)} students to {name}?') != QMessageBox.Yes: return
        new=name not in classes
        if new: classes[name]={'students':[],'sessions':{'Assignment 1':{}}}
        classes[name]['students'].extend(pending)
        try: self.app.save()
        except OSError as e:
            if new: del classes[name]
            else: del classes[name]['students'][-len(pending):]
            QMessageBox.warning(self,'Save failed',str(e)); return
        if new: self.app.classes.addItem(name)
        self.app.classes.setCurrentText(name); self.app.refresh(); self.accept()
