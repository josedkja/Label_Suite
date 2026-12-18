"""Inline QR editor. All generation is offline; saved templates contain geometry only."""
from datetime import date
import queue
import threading
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from . import qr,qr_layout as layout
from .security import local,atomic_bytes
from .windows import scaled
from .ui_helpers import alignment_icon,center_icon,direction_icon


def signature(entry):
    keys={'Website':('kind','url'),'Wi-Fi':('kind','ssid','password','security','hidden'),'Text':('kind','text')}.get(entry['kind'],('kind',))
    return tuple(entry[k] for k in keys)


def generate_entries(entries):
    codes=[];errors=[]
    for i,e in enumerate(entries):
        try:
            kind=e.get('kind')
            if kind=='Website':payload=qr.normalize_url(e.get('url',''))
            elif kind=='Wi-Fi':payload=qr.wifi_payload(e.get('ssid',''),e.get('password',''),e.get('security','WPA/WPA2'),e.get('hidden',False))
            elif kind=='Text':payload=qr.text_payload(e.get('text',''))
            else:raise ValueError('Choose Website, Wi-Fi or Text.')
            codes.append(qr.generate_payload(payload))
        except ValueError as exc:codes.append(None);errors.append(f'QR {i+1}: {exc}')
    return tuple(codes),tuple(errors)


class InlineQR:
    def __init__(self,suite,parent):
        self.suite=suite;self.root=suite.root;self.busy=False;self.pending=True;self.epoch=0;self.job=None;self.results=queue.Queue();self.codes=();self.sources=[];self.errors=();self.images=[];self.drag=None;self.valid=False;self.rendered=None;self.image_key=None;self.cached_image=None;self.history=[]
        self.stock=tk.StringVar(value=suite.settings.get('stocks',{}).get('QR Generator','2 x 1 in'));self.count=tk.IntVar(value=1);self.layout_stock=self.stock.get();self.selected=tk.StringVar(value='0:qr');self.boxes=list(layout.defaults(self.stock.get(),1))
        top=ttk.Frame(parent);top.pack(fill='x',pady=(0,8))
        self.count_buttons=[]
        for n,text in ((1,'Single QR'),(2,'Two QR codes')):
            button=ttk.Button(top,text=text,style='Mode.TButton',command=lambda value=n:self.set_count(value));button.pack(side='left',padx=(0,5));self.count_buttons.append(button)
        stock=ttk.Combobox(top,textvariable=self.stock,values=list(qr.STOCKS),state='readonly',width=18);stock.pack(side='right');stock.bind('<<ComboboxSelected>>',self.reset)
        self.pagebar=ttk.Frame(parent);self.page_buttons=[];self.active_page=0
        self.tabs=ttk.Frame(parent);self.tabs.pack(fill='x');self.inputs=[];self.pages=[];self.groups=[];self.password_entries=[];self.password_shown=[];self.hidden_controls=[];self.text_groups=[];self.text_inputs=[]
        for i in range(2):
            button=ttk.Button(self.pagebar,text=f'QR {i+1}',style='Mode.TButton',command=lambda index=i:self.show_page(index));button.pack(side='left',fill='x',expand=True,padx=(0,5));self.page_buttons.append(button)
            page=ttk.Frame(self.tabs,padding=12);self.pages.append(page)
            variables={key:tk.StringVar(value=value) for key,value in {'kind':'Website','url':'','text':'','ssid':'','password':'','security':'WPA/WPA2','title':'','date':date.today().isoformat()}.items()};variables['hidden']=tk.BooleanVar();self.inputs.append(variables)
            self.field(page,'Type',variables['kind'],('Website','Wi-Fi','Text'))
            website=ttk.Frame(page);wifi=ttk.Frame(page);text_group=ttk.Frame(page);captions=ttk.Frame(page)
            self.field(website,'Website URL',variables['url'])
            ttk.Label(text_group,text='Text').pack(anchor='w',pady=(5,2))
            editor=suite.text_editor(text_group,4);self.text_groups.append(text_group);self.text_inputs.append(editor)
            editor.bind('<<Modified>>',lambda event,index=i:self.text_changed(index))
            variables['text'].trace_add('write',lambda *args,index=i:self.sync_text(index))
            ssid_row=ttk.Frame(wifi);ssid_row.pack(fill='x',pady=(5,2))
            ttk.Label(ssid_row,text='Network name (SSID)').pack(side='left')
            ttk.Checkbutton(ssid_row,text='Hidden network',variable=variables['hidden']).pack(side='right')
            ttk.Entry(wifi,textvariable=variables['ssid']).pack(fill='x',pady=(0,4))
            self.field(wifi,'Security',variables['security'],('WPA/WPA2','WPA2/WPA3','WPA3 (SAE)','WEP','Open'))
            password=ttk.Frame(wifi);password.pack(fill='x');row=ttk.Frame(password);row.pack(fill='x',pady=(5,2))
            ttk.Label(row,text='Password').pack(side='left');shown=tk.BooleanVar(value=False)
            ttk.Checkbutton(row,text='Show password',variable=shown,command=lambda index=i:self.toggle_password(index)).pack(side='right')
            entry=ttk.Entry(password,textvariable=variables['password'],show='*');entry.pack(fill='x',pady=(0,4));self.password_entries.append(entry);self.password_shown.append(shown)
            anchor=ttk.Frame(wifi);anchor.pack(fill='x');self.hidden_controls.append(anchor)
            captions.pack(fill='x');self.field(captions,'Label / purpose',variables['title']);self.field(captions,'Date',variables['date'])
            self.groups.append((website,wifi,captions,password))
            variables['kind'].trace_add('write',lambda *a,index=i:self.switch_type(index))
            variables['security'].trace_add('write',lambda *a,index=i:self.switch_security(index))
            for var in variables.values():var.trace_add('write',self.changed)
            self.switch_type(i)
        self.canvas=tk.Canvas(suite.preview_host,bg='#edf2f7',highlightthickness=0,height=300,takefocus=True)
        self.canvas.bind('<Configure>',lambda e:self.draw());self.canvas.bind('<Button-1>',self.press);self.canvas.bind('<B1-Motion>',self.motion);self.canvas.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None))
        self.canvas.bind('<KeyPress>',self.keyboard_move)
        self.tools=ttk.Frame(suite.preview_card,style='White.TFrame')
        inspector=ttk.Frame(self.tools,style='White.TFrame');inspector.pack(fill='x',pady=(8,4))
        self.item_choice=tk.StringVar();self.item_picker=ttk.Combobox(inspector,textvariable=self.item_choice,state='readonly');self.item_picker.pack(fill='x');self.item_picker.bind('<<ComboboxSelected>>',self.pick_item)
        tools=ttk.Frame(self.tools,style='White.TFrame');tools.pack(fill='x',pady=(8,4))
        self.target_buttons=[]
        for key,text in (('qr','Code'),('title','Purpose'),('date','Date')):
            button=ttk.Button(tools,text=text,style='Mode.TButton',command=lambda kind=key:self.select_target(kind));button.pack(side='left',padx=(0,3));self.target_buttons.append((key,button))
        ttk.Label(tools,text='Box',style='Card.TLabel').pack(side='left',padx=(4,0))
        ttk.Button(tools,text='−',width=3,command=lambda:self.resize(.9)).pack(side='left',padx=3);ttk.Button(tools,text='+',width=3,command=lambda:self.resize(1.1)).pack(side='left')
        fontbar=ttk.Frame(self.tools,style='White.TFrame');fontbar.pack(fill='x',pady=3)
        ttk.Label(fontbar,text='Font (pt)',style='Card.TLabel').pack(side='left');self.font_value=tk.StringVar(value='9')
        self.font_spin=ttk.Spinbox(fontbar,from_=6,to=48,textvariable=self.font_value,width=4,command=self.set_font);self.font_spin.pack(side='left',padx=4);self.font_spin.bind('<Return>',self.set_font);self.font_spin.bind('<FocusOut>',self.set_font)
        self.font_controls=[self.font_spin]
        for text,delta in (('A−',-1),('A+',1)):
            button=ttk.Button(fontbar,text=text,width=3,command=lambda step=delta:self.change_font(step));button.pack(side='left',padx=2);self.font_controls.append(button)
        self.move_group=tk.BooleanVar(value=False);ttk.Checkbutton(fontbar,text='Move QR group',variable=self.move_group).pack(side='right')
        movement=ttk.Frame(self.tools,style='White.TFrame');movement.pack(fill='x',pady=(6,4))
        arrows=ttk.Frame(movement,style='White.TFrame');arrows.pack(side='left')
        self.direction_images=[]
        for text,action,dx,dy,row,col in (('↑','up',0,-1,0,1),('←','left',-1,0,1,0),('→','right',1,0,1,2),('↓','down',0,1,2,1)):
            icon=direction_icon(self.root,action);self.direction_images.append(icon)
            ttk.Button(arrows,text=text,image=icon,compound='none',padding=(6,6),command=lambda x=dx,y=dy:self.nudge(x,y)).grid(row=row,column=col,padx=2,pady=2)
        self.center_image=center_icon(self.root)
        ttk.Button(arrows,text='●',image=self.center_image,compound='none',padding=(6,6),command=lambda:self.align('both')).grid(row=1,column=1,padx=2,pady=2)
        alignment=ttk.Frame(movement,style='White.TFrame');alignment.pack(side='left',padx=(22,0));self.alignment_icons=[]
        for index,action in enumerate(('left','center','right','top','middle','bottom')):
            icon=alignment_icon(self.root,action);self.alignment_icons.append(icon)
            ttk.Button(alignment,text='Align '+action,image=icon,compound='none',padding=(6,6),command=lambda value=action:self.align(value)).grid(row=index//3,column=index%3,padx=3,pady=4)
        files=ttk.Frame(movement,style='White.TFrame');files.pack(side='right',padx=(16,0))
        for text,command,row,col in (('Load layout…',self.load,0,0),('Save layout…',self.save,0,1),('Auto arrange',self.reset,1,0),('Undo',self.undo,1,1)):
            ttk.Button(files,text=text,command=command,padding=(10,6)).grid(row=row,column=col,sticky='ew',padx=3,pady=4)
        placement=[None]
        def fit_actions(event):
            wide=movement.winfo_width()>=arrows.winfo_reqwidth()+alignment.winfo_reqwidth()+files.winfo_reqwidth()+38
            if placement[0]==wide:return
            placement[0]=wide;files.pack_forget()
            files.pack(side='right' if wide else 'bottom',anchor='e',before=arrows,padx=(16,0) if wide else 0,pady=0 if wide else (8,0))
        movement.bind('<Configure>',fit_actions);files.bind('<Configure>',fit_actions)
        actions=ttk.Frame(parent);actions.pack(fill='x',pady=10)
        self.export=ttk.Button(actions,text='Save PNG…',command=self.save_png,state='disabled');self.export.pack(side='left');ttk.Button(actions,text='Clear',command=self.clear).pack(side='right')
        self.change_count(reset=False)
        self.stock.trace_add('write',lambda *args:self.suite.remember_stock('QR Generator',self.stock.get()))

    def field(self,parent,title,variable,choices=None,secret=False):
        ttk.Label(parent,text=title).pack(anchor='w',pady=(5,2))
        widget=ttk.Combobox(parent,textvariable=variable,values=choices,state='readonly') if choices else ttk.Entry(parent,textvariable=variable,show='*' if secret else '')
        widget.pack(fill='x',pady=(0,4));return widget

    def switch_type(self,index):
        self.mask_password(index)
        web,wifi,captions,password=self.groups[index];text=self.text_groups[index]
        for group in (web,wifi,text):group.pack_forget()
        selected={'Website':web,'Wi-Fi':wifi,'Text':text}.get(self.inputs[index]['kind'].get())
        if selected:selected.pack(fill='x',before=captions)
        self.switch_security(index)

    def text_changed(self,index):
        editor=self.text_inputs[index]
        if not editor.edit_modified():return
        editor.edit_modified(False)
        value=editor.get('1.0','end-1c')
        if value!=self.inputs[index]['text'].get():self.inputs[index]['text'].set(value)

    def sync_text(self,index):
        editor=self.text_inputs[index];value=self.inputs[index]['text'].get()
        if editor.get('1.0','end-1c')==value:return
        editor.delete('1.0','end');editor.insert('1.0',value);editor.edit_modified(False)
        editor.edit_reset()

    def switch_security(self,index):
        self.mask_password(index)
        password=self.groups[index][3]
        if self.inputs[index]['security'].get()=='Open':password.pack_forget()
        else:password.pack(fill='x',before=self.groups[index][1].winfo_children()[-1])

    def show(self,visible):
        if visible:
            self.suite.preview_label.pack_forget();self.canvas.pack(fill='both',expand=True,padx=8,pady=8);self.tools.pack(fill='x',after=self.suite.preview_host)
            self.suite.preview_intro.pack_forget();self.draw()
        else:
            for index in range(len(self.password_entries)):self.mask_password(index)
            self.canvas.pack_forget();self.tools.pack_forget();self.suite.preview_label.pack(fill='both',expand=True,padx=12,pady=12)
            self.suite.preview_intro.pack(anchor='w',pady=(3,12),before=self.suite.preview_host)

    def toggle_password(self,index):
        self.password_entries[index].configure(show='' if self.password_shown[index].get() else '*')

    def mask_password(self,index):
        self.password_shown[index].set(False);self.password_entries[index].configure(show='*')

    def set_count(self,value):
        if self.suite.busy:return
        self.remember()
        self.count.set(value);self.change_count()

    def show_page(self,index):
        if index!=self.active_page:self.mask_password(self.active_page)
        self.active_page=min(index,self.count.get()-1)
        for page in self.pages:page.pack_forget()
        self.pages[self.active_page].pack(fill='x')
        if self.count.get()==2:self.pagebar.pack(fill='x',pady=(0,6),before=self.tabs)
        else:self.pagebar.pack_forget()
        for i,button in enumerate(self.page_buttons):
            button.configure(text=f'QR {i+1} · '+self.inputs[i]['kind'].get());button.state(['selected' if i==self.active_page else '!selected'])
        if self.selected.get().split(':')[0]!=str(self.active_page):self.selected.set(f'{self.active_page}:qr')
        if hasattr(self,'canvas'):self.draw()

    def select_target(self,kind):
        self.selected.set(f'{self.active_page}:{kind}');self.canvas.focus_set();self.draw()

    def change_count(self,reset=True):
        if reset:self.boxes=list(layout.defaults(self.stock.get(),self.count.get()))
        for i,button in enumerate(self.count_buttons):button.state(['selected' if i+1==self.count.get() else '!selected'])
        self.item_names={f"QR {int(b.key.split(':')[0])+1} · {dict(qr='Code',title='Purpose',date='Date')[b.key.split(':')[1]]}":b.key for b in self.boxes}
        self.item_picker.configure(values=list(self.item_names))
        self.selected.set(f'{min(self.active_page,self.count.get()-1)}:qr');self.show_page(self.active_page);self.changed()

    def reset(self,*args):
        if self.suite.busy:return
        self.remember()
        from dataclasses import replace
        fonts={b.key:b.font for b in self.boxes}
        self.boxes=[replace(b,font=fonts.get(b.key,0)) for b in layout.defaults(self.stock.get(),self.count.get())];self.layout_stock=self.stock.get();self.selected.set(self.boxes[0].key);self.suite.update_stock_hint();self.notify()

    def snapshot(self):return [{k:v.get() for k,v in e.items()} for e in self.inputs[:self.count.get()]]

    def changed(self,*args):
        self.epoch+=1;self.pending=True;self.valid=False
        if hasattr(self,'export'):
            for i,button in enumerate(self.page_buttons):button.configure(text=f'QR {i+1} · '+self.inputs[i]['kind'].get())
        if not hasattr(self,'export'):return
        if self.job:self.root.after_cancel(self.job)
        self.job=self.root.after(350,self.generate);self.notify()

    def generate(self):
        self.job=None
        if self.busy:self.job=self.root.after(100,self.generate);return
        entries=self.snapshot();epoch=self.epoch;self.busy=True
        def work():
            try:codes,errors=generate_entries(entries)
            except Exception:codes=tuple(None for e in entries);errors=('QR generation failed. Edit the input to retry.',)
            self.results.put((epoch,entries,codes,errors))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        try:
            epoch,sources,codes,errors=self.results.get_nowait();self.busy=False
            if epoch==self.epoch:self.sources=sources;self.codes=codes;self.errors=errors;self.pending=False;self.notify()
        except queue.Empty:pass

    def entries(self):
        entries=[]
        for i,e in enumerate(self.snapshot()):
            code=self.codes[i] if i<len(self.codes) and i<len(self.sources) and signature(e)==signature(self.sources[i]) else None
            entries.append((code,e['title'],e['date']))
        return tuple(entries)

    def image(self):
        if self.pending:raise ValueError('Generating QR…')
        if self.errors:raise ValueError('\n'.join(self.errors))
        key=(self.epoch,self.stock.get(),self.count.get(),tuple(self.boxes))
        if self.image_key!=key:
            self.cached_image=layout.render(self.suite.api,self.stock.get(),self.entries(),self.boxes);self.image_key=key
        return self.cached_image

    def notify(self):
        if self.suite.current=='QR Generator' and not self.suite.busy:self.suite.update_preview()

    def draw(self):
        if not hasattr(self,'canvas') or self.suite.current!='QR Generator':return
        c=self.canvas;c.delete('all');self.images=[];self.valid=False;self.rendered=None
        self.item_choice.set(next((name for name,key in self.item_names.items() if key==self.selected.get()),''))
        box=next(b for b in self.boxes if b.key==self.selected.get());self.font_value.set(str(layout.font_points(box,self.stock.get())))
        for control in self.font_controls:control.configure(state='disabled' if box.key.endswith(':qr') else 'normal')
        for key,button in self.target_buttons:button.state(['selected' if self.selected.get().endswith(':'+key) else '!selected'])
        width,height=qr.STOCKS[self.stock.get()][1];self.scale=min(max(32,c.winfo_width()-24)/width,max(32,c.winfo_height()-24)/height)
        self.origin=((c.winfo_width()-width*self.scale)/2,(c.winfo_height()-height*self.scale)/2);ox,oy=self.origin
        c.create_rectangle(ox,oy,ox+width*self.scale,oy+height*self.scale,fill='white',outline='#bac9da')
        try:self.rendered=self.image();self.valid=True;problem=''
        except (ValueError,OSError) as exc:problem=str(exc) if isinstance(exc,ValueError) else 'Preview could not be rendered.'
        try:
            image=self.rendered or layout.render(self.suite.api,self.stock.get(),self.entries(),self.boxes,partial=True)
            p=scaled(self.suite.api,image,max(1,round(width*self.scale)),max(1,round(height*self.scale)),upscale=True)
            photo=tk.PhotoImage(data=p.ppm(),format='PPM');self.images.append(photo);c.create_image(ox+width*self.scale/2,oy+height*self.scale/2,image=photo)
        except (ValueError,OSError):pass
        for b in self.boxes:
            x,y,w,h=layout.item_rect(b,width,height);x=ox+x*self.scale;y=oy+y*self.scale;w*=self.scale;h*=self.scale
            selected=b.key==self.selected.get()
            if not b.key.endswith(':qr') and not self.inputs[int(b.key.split(':')[0])][b.key.split(':')[1]].get() and not selected:continue
            c.create_rectangle(x,y,x+w,y+h,outline=('#2374ab','#ad6b12')[int(b.key.split(':')[0])],width=3 if selected else 1,dash=() if selected else (3,3))
            if b.key.endswith(':qr') and self.entries()[int(b.key.split(':')[0])][0] is None:c.create_text(x+w/2,y+h/2,text='QR '+str(int(b.key.split(':')[0])+1),fill='#718198')
        self.export.configure(state='normal' if self.valid and not self.suite.busy else 'disabled')
        if not self.suite.busy:
            self.suite.print_button.configure(state='normal' if self.valid else 'disabled')
            self.suite.preview_message.configure(text=problem)
            self.suite.status.configure(text=problem or 'Ready to print.')

    def press(self,event):
        if self.suite.busy:return
        self.canvas.focus_set()
        width,height=qr.STOCKS[self.stock.get()][1];ox,oy=self.origin
        ordered=sorted(self.boxes,key=lambda b:(b.key==self.selected.get(),b.key.split(':')[0]==str(self.active_page)),reverse=True)
        for b in ordered:
            if not b.key.endswith(':qr') and not self.inputs[int(b.key.split(':')[0])][b.key.split(':')[1]].get() and b.key!=self.selected.get():continue
            x,y,w,h=layout.item_rect(b,width,height)
            if ox+x*self.scale<=event.x<=ox+(x+w)*self.scale and oy+y*self.scale<=event.y<=oy+(y+h)*self.scale:self.selected.set(b.key);self.drag=(event.x,event.y);self.drag_saved=False;self.show_page(int(b.key.split(':')[0]));self.draw();return

    def motion(self,event):
        if not self.drag or self.suite.busy:return
        if not self.drag_saved:self.remember();self.drag_saved=True
        width,height=qr.STOCKS[self.stock.get()][1];x,y=self.drag;self.drag=(event.x,event.y)
        self.boxes=layout.group_move(self.boxes,self.selected.get(),(event.x-x)/(width*self.scale),(event.y-y)/(height*self.scale),self.move_group.get());self.notify()

    def remember(self):
        state=(self.layout_stock,self.count.get(),tuple(self.boxes))
        if not self.history or self.history[-1]!=state:self.history.append(state)
        self.history=self.history[-40:]

    def undo(self):
        if self.suite.busy or not self.history:return
        stock,count,boxes=self.history.pop();self.stock.set(stock);self.layout_stock=stock;self.count.set(count);self.boxes=list(boxes)
        self.change_count(reset=False);self.suite.update_stock_hint()

    def pick_item(self,event=None):
        self.selected.set(self.item_names[self.item_choice.get()]);self.canvas.focus_set();self.show_page(int(self.selected.get().split(':')[0]));self.draw()

    def keyboard_move(self,event):
        directions={'Left':(-1,0),'Right':(1,0),'Up':(0,-1),'Down':(0,1)}
        if self.suite.busy or self.suite.current!='QR Generator' or event.widget is not self.canvas or event.keysym not in directions:return
        if event.state & (0x4|0x8):return
        dx,dy=directions[event.keysym];step=10 if event.state & 1 else 1
        self.nudge(dx*step,dy*step);return 'break'

    def nudge(self,dx,dy):
        if self.suite.busy:return
        self.remember()
        width,height=qr.STOCKS[self.stock.get()][1]
        self.boxes=layout.group_move(self.boxes,self.selected.get(),dx/width,dy/height,self.move_group.get());self.notify()
        self.canvas.focus_set()

    def set_font(self,event=None):
        if self.suite.busy or self.selected.get().endswith(':qr'):return
        try:
            value=int(self.font_value.get())
            if not 6<=value<=48:raise ValueError()
        except ValueError:self.suite.preview_message.configure(text='Font must be between 6 and 48 pt.');return
        if next(b for b in self.boxes if b.key==self.selected.get()).font==value:return
        self.remember()
        from dataclasses import replace
        self.boxes=[replace(b,font=value) if b.key==self.selected.get() else b for b in self.boxes];self.notify()

    def change_font(self,delta):
        if self.selected.get().endswith(':qr'):return
        box=next(b for b in self.boxes if b.key==self.selected.get())
        self.font_value.set(str(max(6,min(48,layout.font_points(box,self.stock.get())+delta))));self.set_font()

    def resize(self,factor):
        if self.suite.busy:return
        self.remember()
        try:self.boxes=[layout.resized(b,factor,self.stock.get()) if b.key==self.selected.get() else b for b in self.boxes];self.notify()
        except ValueError as exc:self.suite.preview_message.configure(text=str(exc))

    def align(self,action):
        if self.suite.busy:return
        try:
            boxes=layout.align_selection(self.boxes,self.selected.get(),action,self.stock.get(),self.count.get(),self.move_group.get())
            self.remember();self.boxes=boxes;self.notify();self.canvas.focus_set()
        except ValueError as exc:self.suite.preview_message.configure(text=str(exc))

    def save(self):
        if self.suite.busy:return
        from . import saved_layouts
        name=simpledialog.askstring('Save layout','Layout name:',initialvalue=getattr(self,'template_name','QR layout'),parent=self.root)
        if not name:return
        try:
            path=local(self.suite.layout_root/saved_layouts.RELATIVE/saved_layouts.filename(name))
            if path.exists() and not messagebox.askyesno('Replace layout','Replace the saved layout with this name?',parent=self.root):return
            saved_layouts.save(self.suite.layout_root,name,self.stock.get(),self.count.get(),self.boxes);self.template_name=path.stem;self.suite.status.configure(text='Layout saved.')
        except ValueError as exc:messagebox.showerror('Save layout',str(exc),parent=self.root)
        except OSError:messagebox.showerror('Save layout','The installation layout folder could not be written. Check local write access.',parent=self.root)

    def load(self):
        if self.suite.busy:return
        from .layout_library_ui import choose_layout
        choose_layout(self.root,self.suite.layout_root,self.apply_template)

    def apply_template(self,path,stock,count,boxes):
        if self.suite.busy:return
        layout.validate(stock,count,boxes);self.remember();self.template_name=path.stem;self.stock.set(stock);self.layout_stock=stock;self.count.set(count);self.boxes=list(boxes);self.change_count(reset=False);self.suite.update_stock_hint()

    def save_png(self):
        if not self.valid or self.suite.busy:return
        target=filedialog.asksaveasfilename(parent=self.root,title='Save label PNG',initialfile='qr-label.png',defaultextension='.png',filetypes=[('PNG image','*.png')])
        if not target:return
        try:
            path=local(target)
            if path.suffix.lower()!='.png':raise ValueError()
            atomic_bytes(path,layout.png(self.image()));self.suite.status.configure(text='PNG saved.')
        except (ValueError,OSError):messagebox.showerror('Save PNG','Check the label and choose a writable local PNG path.',parent=self.root)

    def clear(self):
        if self.suite.busy:return
        for index,e in enumerate(self.inputs):
            self.mask_password(index)
            for key in ('url','text','ssid','password','title'):e[key].set('')
            e['date'].set(date.today().isoformat());e['hidden'].set(False)
