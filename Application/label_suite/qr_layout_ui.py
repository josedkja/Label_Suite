"""Inline QR editor. All generation is offline; saved templates contain geometry only."""
from datetime import date
import queue
import threading
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from . import qr,qr_layout as layout
from .security import local,atomic_bytes
from .windows import scaled


def signature(entry):
    keys=('kind','ssid','password','security','hidden') if entry['kind']=='Wi-Fi' else ('kind','url')
    return tuple(entry[k] for k in keys)


def generate_entries(entries):
    codes=[];errors=[]
    for i,e in enumerate(entries):
        try:
            payload=qr.wifi_payload(e['ssid'],e['password'],e['security'],e['hidden']) if e['kind']=='Wi-Fi' else qr.normalize_url(e['url'])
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
        self.tabs=ttk.Frame(parent);self.tabs.pack(fill='x');self.inputs=[];self.pages=[];self.groups=[];self.password_entries=[];self.password_shown=[];self.hidden_controls=[]
        for i in range(2):
            button=ttk.Button(self.pagebar,text=f'QR {i+1}',style='Mode.TButton',command=lambda index=i:self.show_page(index));button.pack(side='left',fill='x',expand=True,padx=(0,5));self.page_buttons.append(button)
            page=ttk.Frame(self.tabs,padding=12);self.pages.append(page)
            variables={key:tk.StringVar(value=value) for key,value in {'kind':'Website','url':'','ssid':'','password':'','security':'WPA/WPA2','title':'','date':date.today().isoformat()}.items()};variables['hidden']=tk.BooleanVar();self.inputs.append(variables)
            self.field(page,'Type',variables['kind'],('Website','Wi-Fi'))
            website=ttk.Frame(page);wifi=ttk.Frame(page);captions=ttk.Frame(page)
            self.field(website,'Website URL',variables['url'])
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
        self.canvas=tk.Canvas(suite.preview_host,bg='#edf2f7',highlightthickness=0,height=350)
        self.canvas.bind('<Configure>',lambda e:self.draw());self.canvas.bind('<Button-1>',self.press);self.canvas.bind('<B1-Motion>',self.motion);self.canvas.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None))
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
        arrows=ttk.Frame(self.tools,style='White.TFrame');arrows.pack(fill='x',pady=3)
        for text,dx,dy in (('←',-1,0),('→',1,0),('↑',0,-1),('↓',0,1)):ttk.Button(arrows,text=text,width=3,command=lambda x=dx,y=dy:self.nudge(x,y)).pack(side='left',padx=(0,3))
        alignment=tk.StringVar(value='Align…');align=ttk.Combobox(arrows,textvariable=alignment,values=('Left','Center','Right','Middle'),state='readonly',width=10);align.pack(side='right');align.bind('<<ComboboxSelected>>',lambda e:(self.align(alignment.get().lower()),alignment.set('Align…')))
        files=ttk.Frame(self.tools,style='White.TFrame');files.pack(fill='x',pady=4)
        ttk.Button(files,text='Load layout…',command=self.load).pack(side='left');ttk.Button(files,text='Save layout…',command=self.save).pack(side='left',padx=4);ttk.Button(files,text='Auto arrange',command=self.reset).pack(side='left')
        ttk.Button(files,text='Undo',command=self.undo).pack(side='left',padx=4)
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
        web,wifi,captions,password=self.groups[index];web.pack_forget();wifi.pack_forget()
        (wifi if self.inputs[index]['kind'].get()=='Wi-Fi' else web).pack(fill='x',before=captions)
        self.switch_security(index)

    def switch_security(self,index):
        self.mask_password(index)
        password=self.groups[index][3]
        if self.inputs[index]['security'].get()=='Open':password.pack_forget()
        else:password.pack(fill='x',before=self.groups[index][1].winfo_children()[-1])

    def show(self,visible):
        if visible:
            self.suite.preview_label.pack_forget();self.canvas.pack(fill='both',expand=True,padx=8,pady=8);self.tools.pack(fill='x',before=self.suite.stock_hint)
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
        self.selected.set(f'{self.active_page}:{kind}');self.draw()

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
        self.selected.set(self.item_names[self.item_choice.get()]);self.show_page(int(self.selected.get().split(':')[0]));self.draw()

    def nudge(self,dx,dy):
        if self.suite.busy:return
        self.remember()
        width,height=qr.STOCKS[self.stock.get()][1]
        self.boxes=layout.group_move(self.boxes,self.selected.get(),dx/width,dy/height,self.move_group.get());self.notify()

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
        self.remember()
        self.boxes=[layout.aligned(b,action) if b.key==self.selected.get() else b for b in self.boxes];self.notify()

    def save(self):
        target=filedialog.asksaveasfilename(parent=self.root,title='Save layout',initialfile='qr-layout.json',defaultextension='.json',filetypes=[('QR layout','*.json')])
        if not target:return
        try:
            path=local(target)
            if path.suffix.lower()!='.json':raise ValueError()
            atomic_bytes(path,layout.dump_template(self.stock.get(),self.count.get(),self.boxes));self.suite.status.configure(text='Layout saved.')
        except (ValueError,OSError):messagebox.showerror('Save layout','Choose a writable local JSON path.',parent=self.root)

    def load(self):
        if self.suite.busy:return
        source=filedialog.askopenfilename(parent=self.root,title='Load layout',filetypes=[('QR layout','*.json')])
        if not source:return
        try:
            path=local(source)
            if path.suffix.lower()!='.json':raise ValueError()
            with path.open('rb') as f:stock,count,boxes=layout.load_template(f.read(layout.MAX_TEMPLATE+1))
            self.remember();self.stock.set(stock);self.layout_stock=stock;self.count.set(count);self.boxes=list(boxes);self.change_count(reset=False);self.suite.update_stock_hint()
        except (ValueError,OSError):messagebox.showerror('Load layout','Choose a valid local Label Suite QR layout file under 16 KB.',parent=self.root)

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
            for key in ('url','ssid','password','title'):e[key].set('')
            e['date'].set(date.today().isoformat());e['hidden'].set(False)
