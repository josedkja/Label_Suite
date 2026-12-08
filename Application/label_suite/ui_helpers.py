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


def alignment_icon(owner,action):
    image=tk.PhotoImage(master=owner,width=24,height=24)
    for offset,length in enumerate((18,12,16)):
        if action in ('left','center','right'):
            x=3 if action=='left' else (24-length)//2 if action=='center' else 21-length
            image.put('#173b63',to=(x,4+offset*7,x+length,6+offset*7))
        else:
            y=3 if action=='top' else (24-length)//2 if action=='middle' else 21-length
            image.put('#173b63',to=(4+offset*7,y,6+offset*7,y+length))
    return image

