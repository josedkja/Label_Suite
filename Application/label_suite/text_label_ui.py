"""A small multiline text editor sharing the suite's preview and print controls."""
import tkinter as tk
from tkinter import ttk
from .text_label import CATEGORY,TextLabel,WIDTH,HEIGHT,ink_bounds,clamp_offset,move_bitmap
from .windows import scaled

class TextLabelEditor:
    def __init__(self,suite,parent):
        self.suite=suite;self.job=None;self.offset=(0,0);self.base_model=None;self.base_image=None;self.base_bounds=None;self.drag=None;self.hit=None;self.photo=None
        card=suite.card(parent,'Label text');self.text=suite.text_editor(card,8);self.text.bind('<<Modified>>',self.text_changed)
        controls=ttk.Frame(card,style='White.TFrame');controls.pack(fill='x',pady=(12,4))
        ttk.Label(controls,text='Font (pt)',style='Card.TLabel').pack(side='left')
        self.font=tk.StringVar(value='14');self.bold=tk.BooleanVar(value=False);self.auto_fit=tk.BooleanVar(value=True);self.align=tk.StringVar(value='center');self.valign=tk.StringVar(value='middle')
        ttk.Spinbox(controls,from_=6,to=48,textvariable=self.font,width=4).pack(side='left',padx=(6,16))
        ttk.Checkbutton(controls,text='Bold',variable=self.bold).pack(side='left',padx=(0,12));ttk.Checkbutton(controls,text='Auto fit',variable=self.auto_fit).pack(side='left')
        self.buttons=[]
        for variable,choices in ((self.align,('Left','Center','Right')),(self.valign,('Top','Middle','Bottom'))):
            row=ttk.Frame(card,style='White.TFrame');row.pack(fill='x',pady=(8,0))
            for name in choices:
                value=name.lower();button=ttk.Button(row,text=name,style='Mode.TButton',command=lambda var=variable,choice=value:self.set_alignment(var,choice));button.pack(side='left',padx=(0,6));self.buttons.append((variable,value,button))
        actions=ttk.Frame(card,style='White.TFrame');actions.pack(fill='x',pady=(12,0));ttk.Button(actions,text='Reset position',command=self.reset_position).pack(side='left');ttk.Button(actions,text='Clear text',command=self.clear).pack(side='right')
        self.canvas=tk.Canvas(suite.preview_host,bg='#edf2f7',highlightthickness=0,takefocus=True)
        self.canvas.bind('<Configure>',lambda e:self.draw(self.suite.preview));self.canvas.bind('<Button-1>',self.press);self.canvas.bind('<B1-Motion>',self.motion);self.canvas.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None));self.canvas.bind('<Motion>',self.hover);self.canvas.bind('<KeyPress>',self.keyboard_move)
        for variable in (self.font,self.bold,self.auto_fit,self.align,self.valign):variable.trace_add('write',self.changed)
        self.update_buttons()

    def update_buttons(self):
        for variable,value,button in self.buttons:button.state(['selected' if variable.get()==value else '!selected'])

    def text_changed(self,event=None):
        if not self.text.edit_modified():return
        self.text.edit_modified(False);self.changed()

    def changed(self,*args):
        self.update_buttons()
        if self.job:self.suite.root.after_cancel(self.job)
        self.job=self.suite.root.after(180,self.refresh)

    def refresh(self):
        self.job=None
        if self.suite.current==CATEGORY and not self.suite.busy:self.suite.update_preview()

    def image(self):
        try:font=int(self.font.get())
        except (ValueError,tk.TclError):raise ValueError('Font size must be between 6 and 48 pt.') from None
        model=TextLabel(self.text.get('1.0','end-1c'),font,self.bold.get(),self.align.get(),self.valign.get(),self.auto_fit.get()).normalized()
        if model!=self.base_model:
            self.base_image=model.image(self.suite.api);self.base_bounds=ink_bounds(self.base_image);self.base_model=model
        self.offset=clamp_offset(self.base_bounds,*self.offset)
        return move_bitmap(self.base_image,*self.offset)

    def show(self,visible):
        self.drag=None
        if visible:self.suite.preview_label.pack_forget();self.canvas.pack(fill='both',expand=True);self.draw(None)
        else:self.canvas.pack_forget()

    def draw(self,image):
        if self.suite.current!=CATEGORY:return
        c=self.canvas;c.delete('all');self.photo=None;self.hit=None
        width=max(32,c.winfo_width()-24);height=max(32,c.winfo_height()-24);ratio=min(width/WIDTH,height/HEIGHT)
        w=max(1,round(WIDTH*ratio));h=max(1,round(HEIGHT*ratio));ox=(c.winfo_width()-w)/2;oy=(c.winfo_height()-h)/2
        if image is None:
            self.drag=None;c.configure(cursor='arrow');c.create_rectangle(ox,oy,ox+w,oy+h,fill='white',outline='#bac9da');return
        try:
            pixels=scaled(self.suite.api,image,w,h,upscale=True);self.photo=tk.PhotoImage(data=pixels.ppm(),format='PPM')
            ox=(c.winfo_width()-pixels.width)/2;oy=(c.winfo_height()-pixels.height)/2;self.scale=(pixels.width/WIDTH,pixels.height/HEIGHT)
            c.create_image(ox,oy,anchor='nw',image=self.photo)
            c.create_rectangle(ox,oy,ox+pixels.width,oy+pixels.height,outline='#bac9da')
            bounds=ink_bounds(image)
            if bounds:
                x,y,bw,bh=bounds;sx,sy=self.scale;self.hit=(ox+x*sx-4,oy+y*sy-4,ox+(x+bw)*sx+4,oy+(y+bh)*sy+4)
                c.create_rectangle(*self.hit,outline='#2374ab',width=2,dash=(3,3))
        except (ValueError,OSError,tk.TclError):
            self.hit=None;c.create_text(c.winfo_width()/2,c.winfo_height()/2,text='Preview could not be displayed.',fill='#718198')

    def hover(self,event):
        inside=self.hit and self.hit[0]<=event.x<=self.hit[2] and self.hit[1]<=event.y<=self.hit[3]
        self.canvas.configure(cursor='fleur' if inside else 'arrow')

    def press(self,event):
        if self.suite.busy:return
        self.drag=None
        if not self.hit:return
        self.canvas.focus_set()
        if self.hit[0]<=event.x<=self.hit[2] and self.hit[1]<=event.y<=self.hit[3]:self.drag=(event.x,event.y,*self.offset)

    def set_position(self,dx,dy):
        if self.suite.busy or self.suite.current!=CATEGORY:return
        try:self.image()
        except (ValueError,OSError,tk.TclError):return
        position=clamp_offset(self.base_bounds,dx,dy)
        if position==self.offset:return
        self.offset=position;self.suite.update_preview()

    def motion(self,event):
        if not self.drag or self.suite.busy:return
        x,y,dx,dy=self.drag;sx,sy=self.scale
        self.set_position(dx+round((event.x-x)/sx),dy+round((event.y-y)/sy))

    def keyboard_move(self,event):
        directions={'Left':(-1,0),'Right':(1,0),'Up':(0,-1),'Down':(0,1)}
        if self.suite.busy or self.suite.current!=CATEGORY or event.widget is not self.canvas or event.keysym not in directions or event.state & (4|8):return
        dx,dy=directions[event.keysym];step=10 if event.state & 1 else 1
        self.set_position(self.offset[0]+dx*step,self.offset[1]+dy*step);return 'break'

    def set_alignment(self,variable,value):
        if self.suite.busy:return
        self.offset=(0,0);variable.set(value);self.changed()

    def reset_position(self):
        if self.suite.busy:return
        self.offset=(0,0);self.drag=None;self.align.set('center');self.valign.set('middle');self.changed()

    def clear(self):
        if self.suite.busy:return
        self.offset=(0,0);self.base_model=None;self.base_image=None;self.base_bounds=None;self.drag=None;self.text.delete('1.0','end');self.text.edit_modified(False);self.changed();self.text.focus_set()
