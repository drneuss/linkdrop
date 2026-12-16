"""LinkDrop 3.2 — floating, append-only link collector."""
import json
import os
import sys
import subprocess
from pathlib import Path
from PySide6.QtCore import Qt, QPoint, QRect, QLockFile, QTimer, QUrl
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QDesktopServices, QKeySequence, QShortcut, QIcon, QPixmap, QCursor
from PySide6.QtWidgets import (QApplication, QWidget, QMenu, QMessageBox, QDialog,
    QVBoxLayout, QHBoxLayout, QCheckBox, QLabel, QSpinBox, QPlainTextEdit,
    QDialogButtonBox, QInputDialog, QSystemTrayIcon, QListWidget, QAbstractItemView, QPushButton,
    QFormLayout, QLineEdit, QComboBox, QFileDialog)
from extract_qt import extract
from linkdrop_size import cm_pixels, resize_margin, enough_visible
from linkdrop_export import new_session, index_batch
from export_qt import ExportDialog
from linkdrop_core import (from_text, from_lines, record, count_links, recent_links,
                           read_settings, append_json, validate_rules, parts, utc)

BASE = Path(__file__).resolve().parent
LOG = BASE/'links.txt'
SETTINGS = BASE/'linkdrop_settings.jsonl'

class Preferences(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('LinkDrop preferences')
        self.resize(520, 570)
        self.parent_box = parent
        lay = QVBoxLayout(self)
        self.checks = {}
        for k, text in [('sound','Play sound after saving'),('flash','Flash on successful drop'),
                        ('top','Always on top'),('show_session','Show session counter'),
                        ('show_total','Show total counter'),('scheme','Separate files by URL scheme'),
                        ('split','Separate files by file type'),('domains','Separate files by known website'),
                        ('dedup_routing','Skip exact duplicates in category routing and actions (master retains all)'),
                        ('actions','Enable automatic actions (only explicit rules)')]:
            cb = QCheckBox(text); cb.setChecked(bool(parent.settings[k])); lay.addWidget(cb); self.checks[k] = cb
        row = QHBoxLayout(); row.addWidget(QLabel('Window opacity (%)'))
        self.opacity = QSpinBox(); self.opacity.setRange(30,100); self.opacity.setValue(int(parent.settings['opacity'])); row.addWidget(self.opacity); lay.addLayout(row)
        lay.addWidget(QLabel('Custom routing rules (JSON array; first matching action wins):'))
        self.rules = QPlainTextEdit(json.dumps(parent.settings['rules'],indent=2,ensure_ascii=False)); lay.addWidget(self.rules,1)
        row = QHBoxLayout()
        b = QPushButton('New rule...'); b.clicked.connect(self.new_rule); row.addWidget(b)
        b = QPushButton('Add example'); b.clicked.connect(self.add_example); row.addWidget(b)
        b = QPushButton('Rule help'); b.clicked.connect(self.help); row.addWidget(b); lay.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save); buttons.rejected.connect(self.reject); lay.addWidget(buttons)
    def new_rule(self):
        try: rules=validate_rules(json.loads(self.rules.toPlainText()))
        except ValueError as e: QMessageBox.warning(self,'Rules',str(e)); return
        d=QDialog(self); d.setWindowTitle('New routing rule'); d.resize(450,330)
        lay=QVBoxLayout(d); lay.addWidget(QLabel('All non-empty match fields must match.'))
        form=QFormLayout(); lay.addLayout(form); fields={}
        for k,label,placeholder in [('host','Website / host','example.com'),('scheme','URL scheme','https'),('extension','File extension','pdf'),('contains','URL contains','optional literal text'),('category','Category filename','research')]:
            f=QLineEdit(); f.setPlaceholderText(placeholder); fields[k]=f; form.addRow(label,f)
        action=QComboBox(); action.addItems(['none','browser','program']); form.addRow('Automatic action',action)
        program=QLineEdit(); browse=QPushButton('Browse...'); r=QHBoxLayout(); r.addWidget(program); r.addWidget(browse); form.addRow('Executable',r)
        def choose():
            filename,_=QFileDialog.getOpenFileName(d,'Choose executable','','Executables (*.exe);;All files (*)')
            if filename: program.setText(filename)
        browse.clicked.connect(choose)
        args=QLineEdit('["{url}"]'); form.addRow('Arguments (JSON array)',args)
        enabled=QCheckBox('Enable this rule'); enabled.setChecked(True); lay.addWidget(enabled)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); lay.addWidget(buttons); buttons.rejected.connect(d.reject)
        def save_rule():
            rule={k:f.text().strip() for k,f in fields.items() if f.text().strip()}; rule.update(action=action.currentText(),enabled=enabled.isChecked())
            try:
                if rule['action']=='program': rule.update(program=program.text().strip(),args=json.loads(args.text()))
                validate_rules(rules+[rule]); self.rules.setPlainText(json.dumps(rules+[rule],indent=2,ensure_ascii=False)); d.accept()
            except ValueError as e: QMessageBox.warning(d,'Rule',str(e))
        buttons.accepted.connect(save_rule); d.exec()
    def add_example(self):
        try:
            r = validate_rules(json.loads(self.rules.toPlainText()))
            r.append({'enabled':False,'host':'example.com','category':'example','action':'browser'})
            self.rules.setPlainText(json.dumps(r,indent=2))
        except ValueError as e:
            QMessageBox.warning(self,'Rules',str(e))
    def help(self):
        QMessageBox.information(self,'Rule help','Match one or more of host (including subdomains), scheme, extension, contains. All specified matchers must match.\n\ncategory: lowercase letters, digits, underscore or hyphen.\naction: none, browser, or program.\n\nExample program rule:\n'+json.dumps({'host':'example.com','action':'program','program':r'C:\Tools\collector.exe','args':['{url}'],'enabled':False},indent=2)+'\n\nEnable the rule and global automatic actions to run it. Browser opens only HTTP/HTTPS. Program is a trusted executable, not a shell command; arguments are passed separately. See README for Python scripts.')
    def save(self):
        try:
            rules = validate_rules(json.loads(self.rules.toPlainText()))
            change = {k:v.isChecked() for k,v in self.checks.items()}
            change.update(opacity=self.opacity.value(),rules=rules)
            self.parent_box.change_settings(change)
            self.accept()
        except Exception as e:
            QMessageBox.warning(self,'Preferences',str(e))

class DropBox(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('LinkDrop 3.2')
        self.settings = read_settings(SETTINGS)
        try: validate_rules(self.settings['rules'])
        except ValueError:
            self.settings['rules'] = []; self.settings['actions'] = False
            QMessageBox.warning(self,'LinkDrop','Stored rules are invalid. Rules and actions disabled for this run.')
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | (Qt.WindowType.WindowStaysOnTopHint if self.settings['top'] else Qt.WindowType(0)))
        self.apply_screen_minimum(QApplication.primaryScreen()); self.resize(170,112)
        self.screen_signal_connected = False
        self.setAcceptDrops(True); self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.session = 0; self.lifetime = count_links(LOG); self.status = 'Drop links here'
        self.session_id = new_session(BASE)
        self.hover = False; self.flash = False; self.flash_phase = -1; self.drag_origin = None; self.drag_geometry = None; self.resize_edges = None
        self.pending_actions = []
        self.action_timer = QTimer(self); self.action_timer.setInterval(80); self.action_timer.timeout.connect(self.run_next_action)
        self.flash_timer = QTimer(self); self.flash_timer.setSingleShot(True); self.flash_timer.timeout.connect(self.advance_flash)
        self.geo_timer = QTimer(self); self.geo_timer.setSingleShot(True); self.geo_timer.setInterval(750); self.geo_timer.timeout.connect(self.save_geometry)
        self.setWindowOpacity(max(.30,min(1.,int(self.settings['opacity'])/100)))
        self.restore_geometry()
        self.shortcuts = []
        for key,callback in [(QKeySequence.StandardKey.Paste,self.paste),('Ctrl+L',self.manual),('Ctrl+H',self.history),('Ctrl+E',self.export_dialog),('Ctrl+,',self.preferences)]:
            sc = QShortcut(QKeySequence(key),self); sc.activated.connect(callback); self.shortcuts.append(sc)
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            pm = QPixmap(32,32); pm.fill(QColor('#1f2631')); p=QPainter(pm); p.setPen(QPen(QColor('#79e5b4'),3)); p.drawLine(16,5,16,21); p.drawLine(8,13,16,21); p.drawLine(16,21,24,13); p.drawLine(6,26,26,26); p.end()
            self.tray = QSystemTrayIcon(QIcon(pm),self); self.tray.setToolTip('LinkDrop')
            self.tray_menu = QMenu(); self.tray_menu.addAction('Show / hide',self.toggle_visible); self.tray_menu.addAction('Insert from clipboard',self.paste); self.tray_menu.addAction('Filter / export',self.export_dialog); self.tray_menu.addAction('Preferences',self.preferences); self.tray_menu.addAction('Exit',self.close)
            self.tray.setContextMenu(self.tray_menu); self.tray.activated.connect(self.tray_activate); self.tray.show()
        self.refresh()
    def apply_screen_minimum(self, screen):
        if screen is None: screen=QApplication.primaryScreen()
        dx=screen.physicalDotsPerInchX() if screen else 96.0
        dy=screen.physicalDotsPerInchY() if screen else 96.0
        self.setMinimumSize(cm_pixels(dx),cm_pixels(dy))
    def showEvent(self,event):
        super().showEvent(event)
        handle=self.windowHandle()
        if handle and not self.screen_signal_connected:
            handle.screenChanged.connect(self.apply_screen_minimum)
            self.screen_signal_connected=True
            self.apply_screen_minimum(handle.screen())
    def shrink_to_minimum(self):
        self.apply_screen_minimum(QApplication.screenAt(self.geometry().center()))
        self.resize(self.minimumSize())
    def restore_geometry(self):
        g=self.settings.get('geometry'); area=QApplication.primaryScreen().availableGeometry()
        if isinstance(g,list) and len(g)==4 and all(isinstance(v,int) for v in g):
            candidate=QRect(*g)
            for screen in QApplication.screens():
                visible=screen.availableGeometry().intersected(candidate)
                if enough_visible(candidate.width(),candidate.height(),visible.width(),visible.height()):
                    self.apply_screen_minimum(screen)
                    self.setGeometry(candidate); return
        self.move(area.right()-self.width()-20,area.bottom()-self.height()-20)
    def change_settings(self, changes):
        delta = {k:v for k,v in changes.items() if self.settings.get(k)!=v}
        if not delta: return
        append_json(SETTINGS,delta); self.settings.update(delta)
        if 'top' in delta:
            visible=self.isVisible(); self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,bool(self.settings['top']))
            if visible: self.show()
        if 'flash' in delta and not delta['flash']: self.end_flash()
        if 'opacity' in delta and self.flash_phase == -1: self.setWindowOpacity(int(self.settings['opacity'])/100)
        if 'actions' in delta and not delta['actions']:
            # Do not silently discard queued actions; log cancellation.
            while self.pending_actions:
                u,r=self.pending_actions.pop(0); self.audit(u,r,'cancelled','Automatic actions disabled')
        self.refresh()
    def save_geometry(self):
        try:
            g=self.geometry(); self.change_settings({'geometry':[g.x(),g.y(),g.width(),g.height()]})
        except OSError as e:
            self.status='Settings write error'; self.setToolTip(str(e)); self.update()
    def moveEvent(self,event):
        if hasattr(self,'geo_timer'): self.geo_timer.start()
        super().moveEvent(event)
    def resizeEvent(self,event):
        if hasattr(self,'geo_timer'): self.geo_timer.start()
        super().resizeEvent(event)
    def visible_total(self): return max(0,self.lifetime-int(self.settings.get('total_base',0)))
    def refresh(self):
        self.setToolTip(f'{self.status}\nSession: {self.session}\nTotal since reset: {self.visible_total()}\nLifetime saved: {self.lifetime}\nAutomatic actions: {"ON" if self.settings["actions"] else "OFF"}\nDrag edges to resize; right-click for options.')
        if self.tray: self.tray.setToolTip(f'LinkDrop | Session {self.session} | Total {self.visible_total()}')
        self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent=QColor('#102416' if self.flash else '#79e5b4' if self.hover else '#66a7e0')
        p.fillRect(self.rect(),QColor('#73ff62' if self.flash else '#273c46' if self.hover else '#1f2631'))
        p.setPen(QPen(accent,3 if self.flash or self.hover else 2)); p.drawRect(self.rect().adjusted(1,1,-2,-2))
        if self.width()<124 or self.height()<94:
            # Compact icon, with unchanged hover/flash colours and tooltip.
            cx,cy=self.width()//2,self.height()//2
            r=max(3,min(self.width(),self.height())//4)
            p.setPen(QPen(accent,2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
            p.drawLine(cx,cy-r,cx,cy+r//2)
            p.drawLine(cx-r//2,cy,cx,cy+r//2)
            p.drawLine(cx,cy+r//2,cx+r//2,cy)
            p.drawLine(cx-r,cy+r,cx+r,cy+r)
            p.end(); return
        lines=[('↓ LINKDROP','#102416' if self.flash else '#ffffff',True),(self.status,accent,False)]
        if self.settings['show_session']: lines.append((f'Session: {self.session:,}','#102416' if self.flash else '#e0e4e8',False))
        if self.settings['show_total']: lines.append((f'Total: {self.visible_total():,}','#102416' if self.flash else '#e0e4e8',False))
        h=(self.height()-14)/len(lines)
        for i,(text,col,bold) in enumerate(lines):
            font=QFont('Segoe UI',max(8,min(22,int(h*.48)+(1 if bold else 0)))); font.setBold(bold); p.setFont(font); p.setPen(QColor(col))
            text=p.fontMetrics().elidedText(text,Qt.TextElideMode.ElideRight,self.width()-16)
            p.drawText(QRect(7,int(7+i*h),self.width()-14,int(h)),Qt.AlignmentFlag.AlignCenter,text)
        p.setPen(QPen(accent,1))
        for d in (4,8,12): p.drawLine(self.width()-d-2,self.height()-2,self.width()-2,self.height()-d-2)
        p.end()
    def edges(self,pos):
        x,y=pos.x(),pos.y(); m=resize_margin(self.width(),self.height())
        return (x<m,x>=self.width()-m,y<m,y>=self.height()-m)
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.drag_origin=event.globalPosition().toPoint(); self.drag_geometry=QRect(self.geometry()); self.resize_edges=self.edges(event.position().toPoint()); event.accept()
    def mouseMoveEvent(self,event):
        if self.drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            d=event.globalPosition().toPoint()-self.drag_origin; g=QRect(self.drag_geometry); l,r,t,b=self.resize_edges
            if not any(self.resize_edges): self.move(g.topLeft()+d)
            else:
                if l: g.setLeft(min(g.right()-self.minimumWidth()+1,g.left()+d.x()))
                if r: g.setRight(max(g.left()+self.minimumWidth()-1,g.right()+d.x()))
                if t: g.setTop(min(g.bottom()-self.minimumHeight()+1,g.top()+d.y()))
                if b: g.setBottom(max(g.top()+self.minimumHeight()-1,g.bottom()+d.y()))
                self.setGeometry(g)
            event.accept(); return
        l,r,t,b=self.edges(event.position().toPoint())
        shape=Qt.CursorShape.SizeFDiagCursor if (l and t or r and b) else Qt.CursorShape.SizeBDiagCursor if (l and b or r and t) else Qt.CursorShape.SizeHorCursor if l or r else Qt.CursorShape.SizeVerCursor if t or b else Qt.CursorShape.ArrowCursor
        self.setCursor(shape)
    def mouseReleaseEvent(self,event): self.drag_origin=None
    def drag_feedback(self,event):
        mime=event.mimeData(); supported=mime.hasUrls() or mime.hasText() or mime.hasHtml() or any('UniformResourceLocator' in f or 'text/x-moz-url' in f for f in mime.formats()); actions=event.possibleActions()
        self.hover=supported and bool(actions & (Qt.DropAction.CopyAction|Qt.DropAction.LinkAction))
        if self.hover: event.setDropAction(Qt.DropAction.CopyAction if actions & Qt.DropAction.CopyAction else Qt.DropAction.LinkAction); event.accept()
        else: event.ignore()
        self.update()
    def dragEnterEvent(self,event): self.drag_feedback(event)
    def dragMoveEvent(self,event): self.drag_feedback(event)
    def dragLeaveEvent(self,event): self.hover=False; self.update(); event.accept()
    def dropEvent(self,event):
        self.drag_feedback(event); accepted=event.isAccepted(); self.hover=False
        if not accepted or not self.save_mime(event.mimeData(),'drop'): event.ignore()
        self.update()
    def paste(self): self.save_mime(QApplication.clipboard().mimeData(),'clipboard')
    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton: self.drag_origin=None; self.paste(); event.accept()
    def save_mime(self,mime,source='drop'):
        try: return self.save_urls(extract(mime),source)
        except Exception as e: self.error(e); return False
    def manual(self):
        text,ok=QInputDialog.getMultiLineText(self,'Add links','Enter or paste links:')
        if ok:
            try: self.save_urls(from_text(text),'manual')
            except Exception as e: self.error(e)
    def error(self,e):
        self.status='Read / write error'; self.refresh(); QMessageBox.critical(self,'LinkDrop',str(e))
    def save_urls(self,urls,source='drop'):
        urls=list(urls)
        start=count_links(LOG)
        n,actions,errors=record(BASE,urls,self.settings)
        if not n: self.status='No URL found'; self.refresh(); return False
        self.session+=n; self.lifetime=start+n
        try: index_batch(BASE,self.session_id,start,urls,source)
        except OSError as e: errors.append(f'Session index: {e}')
        self.status=f'{n} saved' if n!=1 else 'Link saved'
        if errors: self.status='Saved; index/split error'
        if self.settings['sound']:
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_OK)
            except (ImportError,RuntimeError): QApplication.beep()
        self.refresh()
        if self.settings['flash']: self.start_flash()
        self.pending_actions.extend(actions)
        if actions and not self.action_timer.isActive(): self.action_timer.start()
        if errors: QMessageBox.warning(self,'Secondary log error','Master links.txt was saved. Some secondary records failed:\n'+'\n'.join(errors))
        return True
    def start_flash(self):
        # Start on the next GUI turn, after the native drop/clipboard handler
        # returns. Restart the entire sequence for every successful capture.
        self.flash_timer.stop()
        self.flash_phase = 0
        self.flash_timer.start(0)
    def advance_flash(self):
        # Repaint each phase before starting its hold timer. A busy event loop
        # cannot silently skip a phase by consuming its entire display interval.
        phases = ((True, 450), (False, 180), (True, 750))
        if not 0 <= self.flash_phase < len(phases):
            self.end_flash(); return
        self.flash, duration = phases[self.flash_phase]
        self.flash_phase += 1
        self.setWindowOpacity(1.0)
        self.repaint()
        self.flash_timer.start(duration)
    def end_flash(self):
        self.flash_timer.stop()
        self.flash_phase = -1
        self.flash = False
        self.setWindowOpacity(max(.30,min(1.,int(self.settings['opacity'])/100)))
        self.repaint()
    def audit(self,url,rule,status,detail=''):
        try: append_json(BASE/'actions.jsonl',dict(time=utc(),url=url,action=rule.get('action'),status=status,detail=detail))
        except OSError as e:
            self.status='Action log error'; self.refresh(); QMessageBox.warning(self,'Action log',str(e))
    def run_next_action(self):
        if not self.pending_actions: self.action_timer.stop(); return
        url,r=self.pending_actions.pop(0)
        try:
            if not self.settings['actions']: self.audit(url,r,'cancelled'); return
            if r['action']=='browser':
                if parts(url)[0] not in ('http','https'): raise ValueError('Browser actions accept HTTP/HTTPS only')
                if not QDesktopServices.openUrl(QUrl(url)): raise RuntimeError('Browser refused URL')
            elif r['action']=='program':
                path=Path(r['program']).expanduser()
                if not path.is_absolute(): path=BASE/path
                if not path.is_file() or (os.name=='nt' and path.suffix.lower()!='.exe'): raise ValueError('Configure an existing executable (.exe on Windows); no .bat or shell commands')
                args=[str(path)]+[a.replace('{url}',url) for a in r.get('args',['{url}'])]
                subprocess.Popen(args,shell=False,cwd=str(BASE),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.audit(url,r,'launched'); self.status='Action launched'
        except Exception as e: self.audit(url,r,'failed',str(e)); self.status='Saved; action failed'
        self.refresh()
    def open_path(self,path):
        if not path.exists(): QMessageBox.information(self,'LinkDrop',f'Not created yet: {path.name}'); return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))): QMessageBox.warning(self,'LinkDrop',f'Could not open {path}')
    def reset(self,which):
        try:
            if which in ('total','both'): self.change_settings({'total_base':self.lifetime})
            if which in ('session','both'): self.session=0
            self.status='Counter reset'; self.refresh()
        except OSError as e: self.error(e)
    def history(self):
        d=QDialog(self); d.setWindowTitle('Recent links (last 250)'); d.resize(600,360); lay=QVBoxLayout(d)
        w=QListWidget(); w.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection); w.addItems(list(reversed(recent_links(LOG)))); lay.addWidget(w)
        row=QHBoxLayout(); b=QPushButton('Copy selected'); b.clicked.connect(lambda: QApplication.clipboard().setText('\n'.join(i.text() for i in w.selectedItems()))); row.addWidget(b)
        b=QPushButton('Open master log'); b.clicked.connect(lambda:self.open_path(LOG)); row.addWidget(b); b=QPushButton('Close'); b.clicked.connect(d.accept); row.addWidget(b); lay.addLayout(row); d.exec()
    def export_dialog(self):
        try: ExportDialog(self,BASE).exec()
        except Exception as e: self.error(e)
    def start_session(self):
        try:
            self.session_id=new_session(BASE); self.session=0; self.status='New session'; self.refresh()
        except OSError as e: self.error(e)
    def preferences(self): Preferences(self).exec()
    def toggle_visible(self):
        if self.isVisible(): self.hide()
        else: self.show(); self.raise_()
    def tray_activate(self,reason):
        if reason==QSystemTrayIcon.ActivationReason.Trigger: self.toggle_visible()
    def toggle_actions(self):
        enabled=not self.settings['actions']
        if enabled and QMessageBox.question(self,'Automatic actions','Enable configured rules to open URLs or launch programs after saving?')!=QMessageBox.StandardButton.Yes: return
        try: self.change_settings({'actions':enabled})
        except OSError as e: self.error(e)
    def toggle_setting(self,k):
        try: self.change_settings({k:not self.settings[k]})
        except OSError as e: self.error(e)
    def contextMenuEvent(self,event):
        m=QMenu(self); m.addAction('Insert from clipboard (Ctrl+V / double-click)',self.paste); m.addAction('Add links manually (Ctrl+L)',self.manual); m.addAction('Recent links (Ctrl+H)',self.history); m.addAction('Filter / deduplicate / export (Ctrl+E)',self.export_dialog); m.addAction('Start new collection session',self.start_session)
        m.addSeparator(); m.addAction('Open links.txt',lambda:self.open_path(LOG)); m.addAction('Open category folder',lambda:self.open_path(BASE/'categories')); m.addAction('Open action log',lambda:self.open_path(BASE/'actions.jsonl')); m.addAction('Open utility folder',lambda:self.open_path(BASE))
        c=m.addMenu('Counters'); c.addAction(f'Lifetime saved: {self.lifetime:,}').setEnabled(False); c.addAction('Reset session',lambda:self.reset('session')); c.addAction('Reset total',lambda:self.reset('total')); c.addAction('Reset both',lambda:self.reset('both'))
        c.addSeparator()
        for k,label in [('show_session','Show session'),('show_total','Show total')]:
            a=c.addAction(label); a.setCheckable(True); a.setChecked(self.settings[k]); a.triggered.connect(lambda _=False,k=k:self.toggle_setting(k))
        m.addSeparator(); a=m.addAction('Automatic actions'); a.setCheckable(True); a.setChecked(self.settings['actions']); a.triggered.connect(self.toggle_actions)
        a=m.addAction('Deduplicate automatic routing'); a.setCheckable(True); a.setChecked(self.settings['dedup_routing']); a.triggered.connect(lambda:self.toggle_setting('dedup_routing')); m.addAction('Preferences...',self.preferences); m.addAction('Test flash (no link saved)',self.start_flash); m.addAction('Shrink to 1 cm × 1 cm',self.shrink_to_minimum); m.addAction('Reset window size',lambda:self.resize(170,112))
        if self.tray: m.addAction('Hide to tray',self.hide)
        m.addAction('Exit',self.close); m.exec(event.globalPos())
    def closeEvent(self,event):
        self.action_timer.stop()
        while self.pending_actions:
            u,r=self.pending_actions.pop(0); self.audit(u,r,'cancelled','Application closed')
        self.save_geometry()
        if self.tray: self.tray.hide()
        event.accept(); QApplication.quit()


def main():
    app=QApplication(sys.argv); app.setQuitOnLastWindowClosed(False)
    lock=QLockFile(str(BASE/'.linkdrop.lock'))
    if not lock.tryLock(0): QMessageBox.warning(None,'LinkDrop','Another instance may already be running in this folder.'); return 1
    try:
        with LOG.open('ab'): pass
        window=DropBox(); window.show(); return app.exec()
    except Exception as exc:
        QMessageBox.critical(None,'LinkDrop',str(exc)); return 1
    finally: lock.unlock()

if __name__=='__main__': sys.exit(main())
