"""Interactive selection and export panel."""
from pathlib import Path
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QComboBox,
    QLineEdit,QCheckBox,QPushButton,QPlainTextEdit,QFileDialog,QMessageBox)
from PySide6.QtWidgets import QApplication
from linkdrop_core import DEFAULTS, classify
from linkdrop_export import (load_records, filter_records, deduplicate, validate_destination,
                            export_new, export_append, same_path)

class ExportDialog(QDialog):
    def __init__(self,parent,base):
        super().__init__(parent)
        self.base=Path(base); self.parent_box=parent
        self.setWindowTitle('LinkDrop — Filter, deduplicate and export'); self.resize(710,720)
        self.records,self.sessions,warnings=load_records(base)
        self.result=[]
        layout=QVBoxLayout(self)
        info=QLabel(f'{len(self.records):,} master records. Original URLs and duplicates are retained.'); info.setWordWrap(True); layout.addWidget(info)
        if warnings:
            w=QLabel(f'{warnings} session journal entries could not be matched. Unmatched links remain available under Unassigned.'); w.setWordWrap(True); layout.addWidget(w)
        form=QFormLayout(); layout.addLayout(form)
        self.session=QComboBox(); self.session.addItem('All sessions','*'); self.session.addItem('Current session',parent.session_id); self.session.addItem('Unassigned / pre-v3 links','unassigned')
        for sid,date in reversed(list(self.sessions.items())):
            if sid!=parent.session_id: self.session.addItem(f'{date[:19]} UTC — {sid[:8]}',sid)
        form.addRow('Session',self.session)
        self.source=QComboBox(); self.source.addItem('All capture sources','*')
        for source in sorted({r['source'] for r in self.records}): self.source.addItem(source,source)
        form.addRow('Capture source',self.source)
        self.category=QComboBox(); self.category.setEditable(True); self.category.addItem(''); self.category.setPlaceholderText('Any category') if hasattr(self.category,'setPlaceholderText') else None
        cfg=dict(DEFAULTS,rules=parent.settings['rules'])
        self.category.addItems(sorted({c for r in self.records for c in classify(r['url'],cfg)[0]})); form.addRow('Type / category',self.category)
        self.scheme=QLineEdit(); self.scheme.setPlaceholderText('https, magnet, ftp…'); form.addRow('Protocol',self.scheme)
        self.host=QLineEdit(); self.host.setPlaceholderText('example.com (includes subdomains)'); form.addRow('Domain',self.host)
        self.ext=QLineEdit(); self.ext.setPlaceholderText('pdf, jpg, mp4…'); form.addRow('Extension',self.ext)
        self.syntax=QLineEdit(); self.syntax.setPlaceholderText('Text fragment or regular expression'); form.addRow('URL syntax',self.syntax)
        flags=QHBoxLayout(); self.regex=QCheckBox('Regular expression'); self.case=QCheckBox('Case sensitive'); flags.addWidget(self.regex); flags.addWidget(self.case); form.addRow('',flags)
        self.dedup=QComboBox(); self.dedup.addItem('Keep every occurrence','keep'); self.dedup.addItem('Keep first of each exact URL','unique'); self.dedup.addItem('Exclude every repeated URL','singletons'); form.addRow('Deduplication',self.dedup)
        row=QHBoxLayout(); b=QPushButton('Preview / apply filters'); b.clicked.connect(self.preview); row.addWidget(b); b=QPushButton('Copy all results'); b.clicked.connect(self.copy_results); row.addWidget(b); layout.addLayout(row)
        self.count=QLabel(); layout.addWidget(self.count)
        self.preview_text=QPlainTextEdit(); self.preview_text.setReadOnly(True); self.preview_text.setPlaceholderText('Matching links appear here'); layout.addWidget(self.preview_text,1)
        self.create=QCheckBox('Create a separate new TXT file'); self.create.setChecked(True); layout.addWidget(self.create)
        self.newpath=QLineEdit(); self.newpath.setPlaceholderText('New file path (must not exist)'); self.path_row(layout,self.newpath,True)
        self.append=QCheckBox('Append as new lines to an existing TXT file'); layout.addWidget(self.append)
        self.appendpath=QLineEdit(); self.appendpath.setPlaceholderText('Existing file path'); self.path_row(layout,self.appendpath,False)
        self.skip=QCheckBox('When appending, skip URLs already present in destination'); layout.addWidget(self.skip)
        row=QHBoxLayout(); b=QPushButton('Export results'); b.clicked.connect(self.do_export); row.addWidget(b); b=QPushButton('Close'); b.clicked.connect(self.reject); row.addWidget(b); layout.addLayout(row)
        self.preview()
    def path_row(self,layout,field,new):
        row=QHBoxLayout(); row.addWidget(field); b=QPushButton('Browse…'); row.addWidget(b); layout.addLayout(row)
        def browse():
            if new: name,_=QFileDialog.getSaveFileName(self,'Create new text file',str(self.base/'export.txt'),'Text files (*.txt)')
            else: name,_=QFileDialog.getOpenFileName(self,'Append to text file',str(self.base),'Text files (*.txt)')
            if name: field.setText(name)
        b.clicked.connect(browse)
    def preview(self):
        try:
            found=filter_records(self.records,self.parent_box.settings,session=self.session.currentData(),source=self.source.currentData(),category=self.category.currentText().strip(),scheme=self.scheme.text().strip(),host=self.host.text().strip(),extension=self.ext.text().strip(),syntax=self.syntax.text(),regex=self.regex.isChecked(),case_sensitive=self.case.isChecked())
            self.result=deduplicate(found,self.dedup.currentData())
            self.count.setText(f'{len(found):,} matching occurrences; {len(self.result):,} output lines. Preview shows first {min(1000,len(self.result)):,}.')
            self.preview_text.setPlainText('\n'.join(self.result[:1000])); return True
        except Exception as e:
            self.result=[]; self.preview_text.clear(); self.count.setText('Invalid filter'); QMessageBox.warning(self,'Filter error',str(e)); return False
    def copy_results(self):
        if self.preview() and self.result: QApplication.clipboard().setText('\n'.join(self.result))
    def do_export(self):
        if not self.preview(): return
        if not self.result: QMessageBox.information(self,'Export','No matching links.'); return
        try:
            new=validate_destination(self.newpath.text().strip(),self.base) if self.create.isChecked() else None
            old=validate_destination(self.appendpath.text().strip(),self.base) if self.append.isChecked() else None
            if new is None and old is None: raise ValueError('Choose at least one output destination.')
            if new is not None and new.exists(): raise ValueError('New file already exists. Choose a different name.')
            if old is not None and not old.is_file(): raise ValueError('Append destination must be an existing text file.')
            if new is not None and old is not None and same_path(new,old): raise ValueError('Choose two different destinations.')
        except (OSError,ValueError) as e: QMessageBox.warning(self,'Export',str(e)); return
        results=[]; failed=False
        for path,mode in [(new,'new'),(old,'append')]:
            if path is None: continue
            try:
                n=export_new(path,self.result) if mode=='new' else export_append(path,self.result,self.skip.isChecked())
                results.append(f'{n:,} lines {"written" if mode=="new" else "appended"} to {path}')
            except Exception as e:
                results.append(f'{path}: FAILED — {e}'); failed=True
        if failed: QMessageBox.warning(self,'Export results','\n'.join(results))
        else: QMessageBox.information(self,'Export results','\n'.join(results))
