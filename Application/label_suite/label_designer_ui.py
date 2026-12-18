"""Slide-style local label designer with independently selectable objects."""
from dataclasses import replace
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from . import label_designer as design,designer_files
from .security import local
from .ui_helpers import AutoScrollbar,PreviewControls,alignment_icon,center_icon,direction_icon
from .windows import scaled

class LabelDesigner:
    def __init__(self,suite,parent):
        self.suite=suite;self.sync=False;self.job=None;self.drag=None;self.cache={};self.error='';self.photos=[];self.handles={};self.template_name='Label layout'
        value=suite.settings.get('stocks',{}).get(design.CATEGORY,'2 x 1 in')
        if value not in design.STOCKS:value='2 x 1 in'
        self.doc=design.Document(value);self.stock=tk.StringVar(value=value)
        card=suite.card(parent,'Objects');row=ttk.Frame(card,style='White.TFrame');row.pack(fill='x',pady=(0,10));ttk.Label(row,text='Label size',style='Card.TLabel').pack(side='left')
        ttk.Combobox(row,textvariable=self.stock,values=tuple(design.STOCKS),state='readonly',width=19).pack(side='right')
        row=ttk.Frame(card,style='White.TFrame');row.pack(fill='x',pady=(0,8))
        for text,command in (('Add text',self.add_text),('Paste',self.paste),('Open image…',self.open_image)):ttk.Button(row,text=text,command=command).pack(side='left',padx=(0,6))
        holder=ttk.Frame(card,style='White.TFrame');holder.pack(fill='x');holder.columnconfigure(0,weight=1)
        self.objects=ttk.Treeview(holder,show='tree',selectmode='browse',height=5);self.objects.column('#0',width=160);self.objects.grid(row=0,column=0,sticky='ew')
        scroll=AutoScrollbar(holder,command=self.objects.yview);scroll.grid(row=0,column=1,sticky='ns');self.objects.configure(yscrollcommand=scroll.set);self.objects.bind('<<TreeviewSelect>>',self.list_selected)
        row=ttk.Frame(card,style='White.TFrame');row.pack(fill='x',pady=(8,0));self.object_buttons=[]
        for text,command in (('Duplicate',self.duplicate),('Delete',self.delete),('Front',lambda:self.layer(True)),('Back',lambda:self.layer(False))):
            button=ttk.Button(row,text=text,command=command,padding=(8,6));button.pack(side='left',padx=(0,5));self.object_buttons.append(button)
        rotation=ttk.Frame(card,style='White.TFrame')
        rotation.pack(fill='x',pady=(8,0))
        for caption,degrees in (('Rotate left 90°',-90),('Rotate right 90°',90)):
            button=ttk.Button(rotation,text=caption,command=lambda angle=degrees:self.rotate_selected(angle))
            button.pack(side='left',padx=(0,5))
            self.object_buttons.append(button)
        self.properties=suite.card(parent,'Selected text');self.text=suite.text_editor(self.properties,6);self.text.bind('<<Modified>>',self.text_changed);self.text.bind('<Control-v>',self.paste_into_text);self.text.bind('<<Paste>>',self.paste_into_text)
        self.font=tk.StringVar(value='14');self.bold=tk.BooleanVar();self.align=tk.StringVar(value='Left');self.valign=tk.StringVar(value='Middle')
        row=ttk.Frame(self.properties,style='White.TFrame');row.pack(fill='x',pady=(10,6));ttk.Label(row,text='Font (pt)',style='Card.TLabel').pack(side='left');ttk.Spinbox(row,from_=6,to=72,textvariable=self.font,width=4).pack(side='left',padx=(5,14))
        ttk.Checkbutton(row,text='Bold',variable=self.bold).pack(side='left',padx=(0,12))
        self.text_alignment_buttons=[]
        alignment=ttk.Frame(self.properties,style='White.TFrame');alignment.pack(fill='x')
        for column in range(3):alignment.columnconfigure(column,weight=1,uniform='text-alignment')
        for row,(axis,choices) in enumerate((('horizontal',('Left','Center','Right')),('vertical',('Top','Middle','Bottom')))):
            for column,value in enumerate(choices):
                button=ttk.Button(alignment,text=value,style='Mode.TButton',width=0,padding=(8,6),command=lambda direction=axis,choice=value:self.set_text_alignment(direction,choice))
                button.grid(row=row,column=column,sticky='ew',padx=(0,6) if column<2 else 0,pady=(0,6) if row==0 else 0)
                self.text_alignment_buttons.append((axis,value,button))
        self.properties.pack_forget()
        for variable in (self.font,self.bold,self.align,self.valign):variable.trace_add('write',self.format_changed)
        self.stock.trace_add('write',self.stock_changed)
        self.canvas=tk.Canvas(suite.preview_host,bg='#edf2f7',highlightthickness=0,takefocus=True)
        self.canvas.bind('<Configure>',lambda e:self.draw(self.suite.preview));self.canvas.bind('<Button-1>',self.press);self.canvas.bind('<B1-Motion>',self.motion);self.canvas.bind('<ButtonRelease-1>',self.release);self.canvas.bind('<Motion>',self.hover);self.canvas.bind('<Double-1>',self.edit_selected)
        self.canvas.bind('<KeyPress>',self.keyboard);self.canvas.bind('<Control-v>',lambda e:self.paste() or 'break');self.canvas.bind('<Control-z>',lambda e:self.undo() or 'break')
        self.rotated=False
        self.rotate_button=ttk.Button(suite.preview_header,text='Rotate preview',command=self.rotate_view)
        self.tools=ttk.Frame(suite.preview_card,style='White.TFrame');self.tools.configure(padding=(0,12,0,0));movement=ttk.Frame(self.tools,style='White.TFrame');movement.pack(fill='x');self.icons=[]
        arrows=ttk.Frame(movement,style='White.TFrame')
        for text,action,dx,dy,row,col in (('↑','up',0,-1,0,1),('←','left',-1,0,1,0),('→','right',1,0,1,2),('↓','down',0,1,2,1)):
            icon=direction_icon(suite.root,action);self.icons.append(icon)
            ttk.Button(arrows,text=text,image=icon,compound='none',padding=(6,6),command=lambda x=dx,y=dy:self.nudge(x,y)).grid(row=row,column=col,padx=2,pady=2)
        icon=center_icon(suite.root);self.icons.append(icon)
        ttk.Button(arrows,text='●',image=icon,compound='none',padding=(6,6),command=lambda:self.align_object('both')).grid(row=1,column=1,padx=2,pady=2)
        alignment=ttk.Frame(movement,style='White.TFrame')
        for index,action in enumerate(('left','center','right','top','middle','bottom')):
            icon=alignment_icon(suite.root,action);self.icons.append(icon);ttk.Button(alignment,text='Align '+action,image=icon,compound='none',padding=(6,6),command=lambda value=action:self.align_object(value)).grid(row=index//3,column=index%3,padx=3,pady=4)
        actions=ttk.Frame(movement,style='White.TFrame');row=ttk.Frame(actions,style='White.TFrame');row.grid(row=0,column=0,columnspan=2,sticky='e',pady=(0,8));ttk.Label(row,text='Size',style='Card.TLabel').pack(side='left',padx=(0,6))
        ttk.Button(row,text='−',width=3,command=lambda:self.resize_factor(.9),padding=(6,6)).pack(side='left',padx=(0,5));ttk.Button(row,text='+',width=3,command=lambda:self.resize_factor(1.1),padding=(6,6)).pack(side='left')
        self.layout_header=ttk.Frame(row,style='White.TFrame');ttk.Label(self.layout_header,text='Layout',style='Card.TLabel').pack(side='left',padx=(0,6))
        ttk.Button(self.layout_header,text='Save',command=self.save,width=5,padding=(8,5)).pack(side='left',padx=(0,5));ttk.Button(self.layout_header,text='Load',command=self.load,width=5,padding=(8,5)).pack(side='left')
        self.layout_header.pack(side='left',padx=(10,0))
        for text,command,col in (('Undo',self.undo,0),('Clear label',self.clear,1)):
            button=ttk.Button(actions,text=text,command=command,width=0,padding=(8,6));button.grid(row=1,column=col,sticky='ew',padx=(0,5) if col==0 else 0)
            if text=='Undo':self.undo_button=button
        self.control_row=PreviewControls(movement,arrows,alignment,actions)
        self.refresh(rebuild=True,properties=True)

    def warn(self,title,exc):messagebox.showwarning(title,str(exc) if isinstance(exc,ValueError) else 'The local operation could not be completed.',parent=self.suite.root)
    def active(self):return self.suite.current==design.CATEGORY
    def fit_item(self,item,stock=None):
        try:return design.fit_content(self.suite.api,stock or self.doc.stock,item)
        except OSError as exc:raise ValueError('Windows could not measure this object. Try again.') from exc
    def sync_text_alignment_buttons(self):
        item=self.doc.current();enabled=bool(item and item.kind=='text' and not self.suite.busy)
        for axis,value,button in self.text_alignment_buttons:
            selected=bool(item and item.kind=='text' and value.lower()==(item.align if axis=='horizontal' else item.valign))
            button.state(['!disabled' if enabled else 'disabled','selected' if selected else '!selected'])

    def set_text_alignment(self,axis,value):
        if self.suite.busy:return
        item=self.doc.current()
        if not item or item.kind!='text':return
        choices={'horizontal':('Left','Center','Right'),'vertical':('Top','Middle','Bottom')}
        if axis not in choices or value not in choices[axis]:return
        if not self.commit_editor():return
        variable=self.align if axis=='horizontal' else self.valign
        if variable.get()!=value:variable.set(value)
        self.sync_text_alignment_buttons()

    def sync_font(self):
        item=self.doc.current()
        if not item or item.kind!='text':return
        self.sync=True
        try:self.font.set(str(item.font))
        finally:self.sync=False
    def schedule(self):
        if self.job:self.suite.root.after_cancel(self.job)
        self.job=self.suite.root.after(150,self.preview)
    def preview(self):
        self.job=None
        if self.active() and not self.suite.busy:self.suite.update_preview()
    def refresh(self,rebuild=False,properties=False):
        if rebuild:
            self.sync=True
            try:
                for uid in self.objects.get_children():self.objects.delete(uid)
                for item in self.doc.items:self.objects.insert('','end',iid=str(item.uid),text=item.name)
                if self.doc.current():self.objects.selection_set(str(self.doc.selected));self.objects.see(str(self.doc.selected))
            finally:self.sync=False
        if properties:self.load_properties()
        self.sync_text_alignment_buttons()
        for button in self.object_buttons:button.configure(state='normal' if self.doc.current() else 'disabled')
        self.undo_button.configure(state='normal' if self.doc.history else 'disabled');self.schedule()
    def load_properties(self):
        item=self.doc.current();self.error='';self.sync=True
        try:
            if item and item.kind=='text':
                self.properties.pack(fill='x',pady=(0,12));self.text.delete('1.0','end');self.text.insert('1.0',item.text);self.text.edit_modified(False);self.text.edit_reset()
                self.font.set(str(item.font));self.bold.set(item.bold);self.align.set(item.align.title());self.valign.set(item.valign.title())
            else:self.properties.pack_forget()
        finally:self.sync=False
        self.sync_text_alignment_buttons()
    def select(self,uid):
        if not self.suite.busy and not self.commit_editor():return
        self.doc.select(uid)
        if self.doc.current():self.objects.selection_set(str(uid));self.objects.see(str(uid))
        else:
            for old in self.objects.selection():self.objects.selection_remove(old)
        self.load_properties();self.draw(self.suite.preview)
        for button in self.object_buttons:button.configure(state='normal' if self.doc.current() else 'disabled')
    def list_selected(self,event=None):
        if self.sync or self.suite.busy:return
        selected=self.objects.selection();uid=int(selected[0]) if selected else None
        if uid!=self.doc.selected:self.select(uid)
    def add_text(self):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        try:
            item=self.fit_item(design.Item(self.doc.next_id,'text',x=.08,y=.08))
            self.doc.commit(self.doc.items+[item],item.uid);self.doc.next_id+=1
        except ValueError as exc:self.warn('Add text',exc);return
        self.refresh(True,True);self.text.focus_set()
    def commit_editor(self,formatting=False):
        item=self.doc.current()
        if self.sync or not item or item.kind!='text':return True
        try:
            candidate=replace(item,text=design.plain_text(self.text.get('1.0','end-1c')),
                font=int(self.font.get()),bold=self.bold.get(),auto_fit=True,
                align=self.align.get().lower(),valign=self.valign.get().lower())
            if candidate==item:return True
            fitted=self.fit_item(candidate)
            self.doc.update(fitted,token=(item.uid,'format' if formatting else 'text'))
            self.error='';self.sync_font()
            if self.text.get('1.0','end-1c')!=fitted.text:self.load_properties()
            return True
        except (ValueError,tk.TclError) as exc:
            message=str(exc) if isinstance(exc,ValueError) and str(exc).startswith(('Text ','Windows ','Use up to ','Use printable ','This design exceeds ')) else 'Choose a font from 6 to 72 pt and valid text formatting.'
            self.load_properties()
            self.warn('Edit rejected',ValueError(message+' The previous valid text and formatting have been restored.'))
            self.schedule();return False
    def text_changed(self,event=None):
        if not self.text.edit_modified():return
        self.text.edit_modified(False)
        if self.sync or self.suite.busy:return
        self.commit_editor();self.refresh()
    def format_changed(self,*args):
        if self.sync or self.suite.busy:return
        self.commit_editor(formatting=True);self.refresh()
    def stock_changed(self,*args):
        if not self.suite.busy and not self.commit_editor():
            self.sync=True
            try:self.stock.set(self.doc.stock)
            finally:self.sync=False
            return
        if self.sync or self.suite.busy:return
        try:
            stock=self.stock.get()
            if stock==self.doc.stock:return
            items=[self.fit_item(item,stock) for item in self.doc.items]
            selected=self.doc.selected;self.doc.restore(stock,items);self.doc.select(selected)
        except ValueError as exc:
            self.sync=True
            try:self.stock.set(self.doc.stock)
            finally:self.sync=False
            self.warn('Label size',exc);return
        self.suite.remember_stock(design.CATEGORY,self.stock.get());self.suite.apply_designer_printer();self.suite.update_stock_hint();self.refresh(True,True)
    def add_image(self,image):
        if not self.suite.busy and not self.commit_editor():return
        image=scaled(self.suite.api,image,design.MAX_IMAGE_SIDE,design.MAX_IMAGE_SIDE).thermal();self.doc.add_image(image);self.doc.update(design.fit_content(self.suite.api,self.doc.stock,self.doc.current()),record=False);self.refresh(True,True);self.canvas.focus_set()
    def paste(self):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        try:
            owner=self.suite.root.winfo_id();kind=self.suite.api.clipboard_kind(owner)
            if kind=='image':self.add_image(self.suite.api.paste_image(owner))
            elif kind=='text':
                item=self.fit_item(design.Item(self.doc.next_id,'text',x=.08,y=.08,text=design.plain_text(self.suite.api.paste_text(owner))))
                self.doc.commit(self.doc.items+[item],item.uid);self.doc.next_id+=1;self.refresh(True,True);self.text.focus_set()
            else:raise ValueError('Copy text or capture an image with Win + Shift + S, then paste.')
        except (OSError,ValueError) as exc:self.warn('Paste',exc)
    def paste_into_text(self,event=None):
        if self.suite.busy:return 'break'
        try:
            owner=self.suite.root.winfo_id()
            if self.suite.api.clipboard_kind(owner)=='image':self.paste();return 'break'
            value=design.plain_text(self.suite.api.paste_text(owner));item=self.doc.current()
            if not item or item.kind!='text':self.paste();return 'break'
            selection=self.text.tag_ranges('sel');start,end=(selection[0],selection[1]) if selection else ('insert','insert')
            result=design.plain_text(self.text.get('1.0',start)+value+self.text.get(end,'end-1c'))
            self.doc.update(self.fit_item(replace(item,text=result)),token=(item.uid,'text'));self.sync_font()
            self.sync=True
            try:self.text.delete(start,end);self.text.insert(start,value);self.text.edit_modified(False)
            finally:self.sync=False
            self.error='';self.refresh()
        except (ValueError,OSError,tk.TclError) as exc:self.warn('Paste',exc)
        return 'break'
    def open_image(self):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        path=filedialog.askopenfilename(parent=self.suite.root,title='Open image',filetypes=[('Images','*.png *.jpg *.jpeg *.bmp *.gif')])
        if path:
            try:self.add_image(self.suite.api.load_image(local(path)))
            except (OSError,ValueError) as exc:self.warn('Open image',exc)
    def delete(self):
        if not self.suite.busy and not self.commit_editor():return
        if not self.suite.busy:self.doc.delete();self.refresh(True,True)
    def duplicate(self):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        item=self.doc.current()
        if not item:return
        try:
            new=replace(item,uid=self.doc.next_id);new=design.moved(new,.04,.04);self.doc.commit(self.doc.items+[new],new.uid);self.doc.next_id+=1;self.refresh(True,True)
        except ValueError as exc:self.warn('Duplicate',exc)
    def layer(self,front):
        if not self.suite.busy and not self.commit_editor():return
        if not self.suite.busy:self.doc.layer(front);self.refresh(True,False)
    def clear(self):
        if not self.suite.busy and not self.commit_editor():return
        if not self.suite.busy:self.doc.clear();self.refresh(True,True)
    def undo(self):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        old_stock=self.doc.stock;self.doc.undo();self.sync=True
        try:self.stock.set(self.doc.stock)
        finally:self.sync=False
        self.suite.remember_stock(design.CATEGORY,self.doc.stock)
        if old_stock!=self.doc.stock:self.suite.apply_designer_printer()
        self.suite.update_stock_hint();self.refresh(True,True)
    def align_object(self,action):
        if not self.suite.busy and not self.commit_editor():return
        item=self.doc.current()
        if self.rotated:action={'left':'bottom','right':'top','center':'middle','top':'left','bottom':'right','middle':'center'}.get(action,action)
        if item and not self.suite.busy:self.doc.update(design.aligned(item,action));self.refresh();self.canvas.focus_set()
    def nudge(self,dx,dy):
        if not self.suite.busy and not self.commit_editor():return
        item=self.doc.current()
        if not item or self.suite.busy:return
        width,height=design.STOCKS[self.doc.stock][0]
        dx,dy=self.document_delta(dx,dy)
        self.doc.update(design.moved(item,dx/width,dy/height),token=(item.uid,'nudge'));self.preview();self.refresh();self.canvas.focus_set()
    def resize_factor(self,factor):
        if not self.suite.busy and not self.commit_editor():return
        item=self.doc.current()
        if not item or self.suite.busy:return
        try:self.doc.update(design.scale_content(self.suite.api,self.doc.stock,item,factor));self.refresh(properties=True)
        except (OSError,ValueError) as exc:self.warn('Resize object',exc)
    def image(self):
        if not self.commit_editor():raise ValueError("The last edit was rejected. Review the restored text before printing.")
        self.cache={key:value for key,value in self.cache.items() if key[0]==self.doc.revision}
        if self.error:raise ValueError(self.error)
        key=(self.doc.revision,False)
        if key not in self.cache:
            try:value=design.render(self.suite.api,self.doc.stock,self.doc.items)
            except ValueError as exc:value=str(exc)
            self.cache={key:value}
        value=self.cache[key]
        if isinstance(value,str):raise ValueError(value)
        return value
    def show(self,visible):
        self.drag=None
        if visible:self.suite.preview_label.pack_forget();self.rotate_button.pack(side='right');self.canvas.pack(fill='both',expand=True);self.tools.pack(fill='x',after=self.suite.preview_host);self.draw(None)
        else:self.rotate_button.pack_forget();self.canvas.pack_forget();self.tools.pack_forget()
    def rotate_selected(self,degrees):
        if self.suite.busy or not self.commit_editor():return
        item=self.doc.current()
        if not item:return
        try:self.doc.update(design.rotate_item(self.suite.api,self.doc.stock,item,degrees))
        except (ValueError,OSError) as exc:self.warn('Rotate object',exc);return
        self.refresh(properties=True)
        self.canvas.focus_set()

    def rotate_view(self):
        self.drag=None
        self.rotated=not self.rotated
        self.draw(self.suite.preview)

    def document_delta(self,dx,dy):
        return (dy,-dx) if self.rotated else (dx,dy)

    def draw(self,image=None):
        if not self.active():return
        self.cache={key:value for key,value in self.cache.items() if key[0]==self.doc.revision}
        c=self.canvas;c.delete('all');self.photos=[];self.handles={};(width,height),_=design.STOCKS[self.doc.stock]
        if image is not None and (image.width,image.height)!=(width,height):image=None
        if self.rotated:width,height=height,width
        ratio=min(max(32,c.winfo_width()-24)/width,max(32,c.winfo_height()-24)/height);w=max(1,round(width*ratio));h=max(1,round(height*ratio));self.scale=(w/width,h/height);self.origin=((c.winfo_width()-w)/2,(c.winfo_height()-h)/2);ox,oy=self.origin
        try:
            if image is None:
                key=(self.doc.revision,True)
                if key not in self.cache:self.cache[key]=design.render(self.suite.api,self.doc.stock,self.doc.items,partial=True)
                image=self.cache[key]
            if self.rotated:image=image.rotate()
            preview=scaled(self.suite.api,image,w,h,upscale=True);photo=tk.PhotoImage(data=preview.ppm(),format='PPM');self.photos.append(photo);w,h=preview.width,preview.height;self.scale=(w/width,h/height);self.origin=((c.winfo_width()-w)/2,(c.winfo_height()-h)/2);ox,oy=self.origin;c.create_image(ox,oy,anchor='nw',image=photo)
        except (ValueError,OSError,tk.TclError):c.create_rectangle(ox,oy,ox+w,oy+h,fill='white',outline='')
        c.create_rectangle(ox,oy,ox+w,oy+h,outline='#bac9da')
        for item in self.doc.items:
            x,y,bw,bh=design.rect(item,self.doc.stock)
            if self.rotated:x,y,bw,bh=width-y-bh,x,bh,bw
            sx,sy=self.scale;x=ox+x*sx;y=oy+y*sy;bw*=sx;bh*=sy
            if item.kind=='text' and not item.text.strip():c.create_rectangle(x,y,x+bw,y+bh,outline='#ccd7e3',dash=(3,3));c.create_text(x+bw/2,y+bh/2,text=item.name,fill='#718198')
            if item.uid!=self.doc.selected:continue
            c.create_rectangle(x,y,x+bw,y+bh,outline='#2374ab',width=2)
            for handle,hx,hy in (('nw',x,y),('n',x+bw/2,y),('ne',x+bw,y),('e',x+bw,y+bh/2),('se',x+bw,y+bh),('s',x+bw/2,y+bh),('sw',x,y+bh),('w',x,y+bh/2)):
                if self.rotated:handle={'nw':'sw','n':'w','ne':'nw','e':'n','se':'ne','s':'e','sw':'se','w':'s'}[handle]
                self.handles[handle]=(hx,hy);c.create_rectangle(hx-4,hy-4,hx+4,hy+4,fill='white',outline='#2374ab')
    def point(self,event):
        width,height=design.STOCKS[self.doc.stock][0];ox,oy=self.origin;sx,sy=self.scale
        if self.rotated:return (event.y-oy)/(width*sy),1-(event.x-ox)/(height*sx)
        return (event.x-ox)/(width*sx),(event.y-oy)/(height*sy)
    def press(self,event):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        self.canvas.focus_set();self.drag=None;item=self.doc.current()
        for handle,(x,y) in self.handles.items():
            if abs(event.x-x)<=7 and abs(event.y-y)<=7 and item:self.drag=('resize',item,event.x,event.y,handle,False);return
        x,y=self.point(event)
        for item in reversed(self.doc.items):
            if item.x<=x<=item.x+item.w and item.y<=y<=item.y+item.h:self.select(item.uid);self.drag=('move',item,event.x,event.y,None,False);return
        self.select(None)
    def motion(self,event):
        if not self.drag or self.suite.busy:return
        kind,item,x,y,handle,saved=self.drag;width,height=design.STOCKS[self.doc.stock][0];sx,sy=self.scale;dx,dy=self.document_delta((event.x-x)/sx,(event.y-y)/sy);dx/=width;dy/=height
        if kind=='resize':
            box=design.resized(item,handle,dx,dy,self.doc.stock)
            if item.kind=='text':
                factor=min(box.w/item.w,box.h/item.h) if len(handle)==2 else box.w/item.w if handle in ('e','w') else box.h/item.h
                try:moved=design.scale_content(self.suite.api,self.doc.stock,item,factor)
                except (OSError,ValueError):self.error='This object could not be resized. Try again.';self.schedule();return
            else:moved=design.fit_content(self.suite.api,self.doc.stock,box)
            moved=replace(moved,x=max(0,min(1-moved.w,item.x+item.w-moved.w if 'w' in handle else item.x)),y=max(0,min(1-moved.h,item.y+item.h-moved.h if 'n' in handle else item.y)))
        else:moved=design.moved(item,dx,dy)
        if moved==self.doc.current():return
        if not saved:self.doc.remember();self.drag=(kind,item,x,y,handle,True)
        self.doc.update(moved,record=False);self.preview()
    def release(self,event=None):self.drag=None;self.refresh(properties=True)
    def hover(self,event):
        handle=any(abs(event.x-x)<=7 and abs(event.y-y)<=7 for x,y in self.handles.values());x,y=self.point(event)
        inside=any(item.x<=x<=item.x+item.w and item.y<=y<=item.y+item.h for item in self.doc.items)
        self.canvas.configure(cursor='crosshair' if handle else 'fleur' if inside else 'arrow')
    def edit_selected(self,event=None):
        item=self.doc.current()
        if item and item.kind=='text':self.text.focus_set()
    def keyboard(self,event):
        if self.suite.busy or not self.active() or event.widget is not self.canvas:return
        if event.keysym in ('Delete','BackSpace'):self.delete();return 'break'
        directions={'Left':(-1,0),'Right':(1,0),'Up':(0,-1),'Down':(0,1)};item=self.doc.current()
        if item and event.keysym in directions and not event.state & (4|8):
            dx,dy=directions[event.keysym];step=10 if event.state&1 else 1;self.nudge(dx*step,dy*step);return 'break'
    def save(self):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        if self.error:self.warn('Save design',ValueError(self.error));return
        name=simpledialog.askstring('Save designer layout','Layout name:',initialvalue=self.template_name,parent=self.suite.root)
        if not name:return
        try:
            path=local(self.suite.layout_root/designer_files.RELATIVE/designer_files.filename(name))
            if path.exists() and not messagebox.askyesno('Replace layout','Replace the saved design with this name?',parent=self.suite.root):return
            path=designer_files.save(self.suite.layout_root,name,self.doc.stock,self.doc.items);self.template_name=path.stem;self.saved_design=(self.doc.stock,tuple(self.doc.items));self.suite.status.configure(text='Design saved.')
        except (OSError,ValueError) as exc:self.warn('Save design',exc)
    def load(self):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        from .designer_library_ui import choose_design
        choose_design(self.suite.root,self.suite.layout_root,self.apply_layout)
    def apply_layout(self,path,stock,items):
        if not self.suite.busy and not self.commit_editor():return
        if self.suite.busy:return
        try:items=[self.fit_item(item,stock) for item in items]
        except ValueError as exc:self.warn('Load design',exc);return
        old_stock=self.doc.stock;self.doc.restore(stock,items);self.template_name=path.stem;self.saved_design=(stock,tuple(self.doc.items));self.sync=True
        try:self.stock.set(stock)
        finally:self.sync=False
        self.suite.remember_stock(design.CATEGORY,stock)
        if old_stock!=stock:self.suite.apply_designer_printer()
        self.suite.update_stock_hint();self.refresh(True,True)
