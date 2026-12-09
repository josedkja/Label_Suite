"""Compact page switching and scrollbars shown only for overflowing content."""
import tkinter as tk
from tkinter import ttk

class AutoScrollbar(ttk.Scrollbar):
    def set(self,first,last):
        super().set(first,last)
        needed=float(first)>.00001 or float(last)<.99999
        manager=self.winfo_manager()
        if manager in ('pack','grid'):
            self._placement=(manager,self.pack_info() if manager=='pack' else None)
        placement=getattr(self,'_placement',None)
        if not placement:return
        if needed and not manager:
            if placement[0]=='grid':self.grid()
            else:self.pack(**placement[1])
        elif not needed and manager:
            if manager=='grid':self.grid_remove()
            elif manager=='pack':self.pack_forget()

class StackedPages(ttk.Frame):
    """Frame pages with the same selection event, without notebook borders."""
    def __init__(self,*args,**kwargs):super().__init__(*args,**kwargs);self.pages=[];self.current=None
    def add(self,page,**kwargs):
        self.pages.append(page)
        if self.current is None:self.select(page)
    def select(self,page=None):
        if page is None:return str(self.current) if self.current is not None else ''
        target=next((p for p in self.pages if str(p)==str(page)),None)
        if target is None or target is self.current:return
        for item in self.pages:item.pack_forget()
        self.current=target;target.pack(fill='both',expand=True)
        self.event_generate('<<NotebookTabChanged>>',when='tail')


class PreviewControls:
    """Measure independent control groups without letting their width enlarge the card."""
    def __init__(self,parent,arrows,alignment,actions):
        self.parent=parent;self.groups=(arrows,alignment,actions);self.mode=None;self.height=None
        parent.grid_propagate(False);parent.columnconfigure(2,weight=1)
        parent.bind('<Configure>',self.layout)
        for group in self.groups:group.bind('<Configure>',self.layout)
        self.layout()
    def layout(self,event=None):
        width=max(1,self.parent.winfo_width());sizes=[(max(1,g.winfo_reqwidth()),max(1,g.winfo_reqheight())) for g in self.groups];gap=12
        if width>=sum(w for w,h in sizes)+2*gap:mode='wide';height=max(h for w,h in sizes)
        elif width>=sizes[0][0]+sizes[1][0]+gap:mode='wrapped';height=max(sizes[0][1],sizes[1][1])+gap+sizes[2][1]
        else:mode='stacked';height=sum(h for w,h in sizes)+2*gap
        if self.height!=height:self.height=height;self.parent.configure(height=height)
        if self.mode==mode:return
        self.mode=mode
        for group in self.groups:group.grid_forget()
        arrows,alignment,actions=self.groups
        if mode=='wide':
            arrows.grid(row=0,column=0);alignment.grid(row=0,column=1,padx=(gap,0));actions.grid(row=0,column=3,sticky='e',padx=(gap,0))
        elif mode=='wrapped':
            arrows.grid(row=0,column=0);alignment.grid(row=0,column=1,padx=(gap,0));actions.grid(row=1,column=0,columnspan=4,sticky='e',pady=(gap,0))
        else:
            arrows.grid(row=0,column=0,columnspan=4,sticky='w');alignment.grid(row=1,column=0,columnspan=4,sticky='w',pady=(gap,0));actions.grid(row=2,column=0,columnspan=4,sticky='e',pady=(gap,0))


def alignment_icon(owner,action):
    if action not in ('left','center','right','top','middle','bottom'):raise ValueError('Unknown alignment action.')
    image=tk.PhotoImage(master=owner,width=28,height=28)
    horizontal=action in ('left','center','right');index=('left','center','right').index(action) if horizontal else ('top','middle','bottom').index(action);axis=(4,14,24)[index]
    for offset,length in enumerate((16,8)):
        start=axis if index==0 else axis-length//2 if index==1 else axis-length
        bounds=(start,7+offset*10,start+length,12+offset*10) if horizontal else (7+offset*10,start,12+offset*10,start+length)
        image.put('#173b63',to=bounds)
    image.put('#2374ab',to=(axis,3,axis+1,25) if horizontal else (3,axis,25,axis+1))
    return image


def center_icon(owner):
    image=tk.PhotoImage(master=owner,width=28,height=28)
    for bounds in ((5,5,23,6),(5,22,23,23),(5,5,6,23),(22,5,23,23)):
        image.put('#173b63',to=bounds)
    for offset,length in enumerate((4,6,8,8,8,8,6,4)):
        image.put('#173b63',to=(14-length//2,10+offset,14+length//2,11+offset))
    return image


def direction_icon(owner,action):
    if action not in ('left','right','up','down'):raise ValueError('Unknown movement action.')
    image=tk.PhotoImage(master=owner,width=28,height=28)
    # Construct one crisp up arrow and rotate its pixels for the other directions.
    for x in range(28):
        for y in range(28):
            shaft=13<=x<=14 and 8<=y<=23
            head=5<=y<=14 and abs(abs(x-13.5)-(y-5))<=1
            if not (shaft or head):continue
            px,py=(x,y) if action=='up' else (27-x,27-y) if action=='down' else (y,27-x) if action=='left' else (27-y,x)
            image.put('#173b63',to=(px,py,px+1,py+1))
    return image

