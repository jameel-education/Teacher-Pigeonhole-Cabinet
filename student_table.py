import csv,io
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt
from paste_students import parse_clipboard,validate_rows
class Students(QDialog):
    def __init__(self,parent,new=False):
        super().__init__(parent); self.app=parent; self.new=new; self.old=[] if new else parent.current()['students']; self.setWindowTitle('New Cabinet' if new else 'Manage Students'); self.resize(900,580)
        l=QVBoxLayout(self); self.name=QLineEdit('' if new else parent.classes.currentText()); self.name.setReadOnly(not new); l.addWidget(QLabel('Cabinet name')); l.addWidget(self.name)
        self.table=QTableWidget(0,3); self.table.setHorizontalHeaderLabels(['Student ID','Full Name','Email Address']); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.ExtendedSelection); l.addWidget(self.table)
        for s in self.old:
            if s.get('active',True): self.add([s['id'],s['name'],s['email']],s['id'])
        bar=QHBoxLayout(); l.addLayout(bar)
        for label,fn in [('Add Rows',lambda:[self.add(['','','']) for _ in range(5)]),('Paste from Excel',self.paste),('Import CSV / Excel',self.load),('Delete Selected',self.delete),('CSV Template',parent.template)]:
            b=QPushButton(label); b.clicked.connect(fn); bar.addWidget(b)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu); self.table.customContextMenuRequested.connect(self.menu)
        b=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); b.button(QDialogButtonBox.Save).setText('Save and Update Cabinet'); b.accepted.connect(self.commit); b.rejected.connect(self.reject); l.addWidget(b)
    def add(self,row,original=None):
        r=self.table.rowCount(); self.table.insertRow(r)
        for c,v in enumerate(row):
            i=QTableWidgetItem(str(v)); self.table.setItem(r,c,i)
            if c==0 and original is not None: i.setData(Qt.UserRole,original); i.setFlags(i.flags() & ~Qt.ItemIsEditable)
    def menu(self,pos):
        m=QMenu(self); a=m.addAction('Delete Selected');
        if m.exec(self.table.viewport().mapToGlobal(pos))==a:self.delete()
    def delete(self):
        rows=sorted({i.row() for i in self.table.selectedIndexes()},reverse=True)
        if rows and QMessageBox.question(self,'Delete students',f'Remove {len(rows)} selected rows from the class list? Changes apply when saved.')==QMessageBox.Yes:
            for r in rows:self.table.removeRow(r)
    def paste(self):
        try:
            for row in parse_clipboard(QApplication.clipboard().text()):self.add(row)
        except Exception as e:QMessageBox.warning(self,'Paste',str(e))
    def load(self):
        p,_=QFileDialog.getOpenFileName(self,'Import','','Student lists (*.csv *.xlsx)')
        if not p:return
        try:
            if p.lower().endswith('.xlsx'):
                from openpyxl import load_workbook
                book=load_workbook(p,read_only=True,data_only=True); rows=list(book.active.values); book.close()
            else:
                with open(p,encoding='utf-8-sig',newline='') as f:rows=list(csv.reader(f))
            buf=io.StringIO(); csv.writer(buf,delimiter='\t').writerows(rows)
            for row in parse_clipboard(buf.getvalue()):self.add(row)
        except Exception as e:QMessageBox.warning(self,'Import',str(e))
    def commit(self):
        name=self.name.text().strip(); classes=self.app.data['classes']
        if not name or (self.new and any(n.casefold()==name.casefold() for n in classes)):QMessageBox.warning(self,'Cabinet','Enter a unique cabinet name.');return
        rows=[[self.table.item(r,c).text() if self.table.item(r,c) else '' for c in range(3)] for r in range(self.table.rowCount())]
        students,errors=validate_rows(rows,[])
        if errors:QMessageBox.warning(self,'Check rows','\n'.join(f'Row {i+1}: {e}' for i,e in errors.items()));return
        oldids={s['id'].casefold():s for s in self.old}; newids={s['id'].casefold() for s in students}
        for s in students:
            old=oldids.get(s['id'].casefold())
            if old:s['id']=old['id']
        removed=[dict(s,active=False) for s in self.old if s['id'].casefold() not in newids]
        if not self.new and any(s.get('active',True) and s['id'].casefold() not in newids for s in self.old):
            if QMessageBox.question(self,'Update cabinet','Removed students will disappear from the cabinet. Their existing records and unsent file references are retained. Continue?')!=QMessageBox.Yes:return
        if self.new:classes[name]={'students':students,'sessions':{},'activities':{}}
        else:classes[name]['students']=students+removed
        self.app.save()
        if self.new:self.app.classes.addItem(name)
        self.app.classes.setCurrentText(name); self.app.refresh(); self.accept()
