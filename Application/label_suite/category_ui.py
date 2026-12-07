"""One draft list for category order and visibility; changes apply on Save."""
import tkinter as tk
from tkinter import ttk,messagebox
from .model import category_order,visible_categories,InputError

class CategoryDraft:
    def __init__(self,settings):
        self.order=category_order(settings.get('order',[]));visible=visible_categories(settings)
        self.enabled={name:name in visible for name in self.order}
    def move(self,name,index):
        if name not in self.order:return
        self.order.remove(name);self.order.insert(max(0,min(len(self.order),index)),name)
    def toggle(self,name):
        if name not in self.enabled:return
        if self.enabled[name] and sum(self.enabled.values())==1:raise InputError('Keep at least one category enabled.')
        self.enabled[name]=not self.enabled[name]
    def snapshot(self):return {'order':list(self.order),'enabled':dict(self.enabled)}

class CategoryList:
    def __init__(self,parent,settings,owner,printers=()):
        self.owner=owner;self.draft=CategoryDraft(settings);self.dragged=None;self.printers=dict(settings.get('printers',{}));self.installed=list(printers);self.selected=None
        self.view=ttk.Treeview(parent,columns=('visibility','printer'),show='tree headings',selectmode='browse',height=6)
        self.view.heading('#0',text='Category');self.view.column('#0',width=220,minwidth=150)
        self.view.heading('visibility',text='Visibility');self.view.column('visibility',width=100,stretch=False)
        self.view.heading('printer',text='Default printer');self.view.column('printer',width=350,minwidth=160)
        self.view.tag_configure('enabled',foreground='#22804a');self.view.tag_configure('disabled',foreground='#b42318');self.view.pack(fill='x',pady=(0,10))
        for name in self.draft.order:self.view.insert('', 'end',iid=name,text='≡  '+name,values=('Enabled' if self.draft.enabled[name] else 'Disabled',self.printers.get(name,'') or 'Choose manually'),tags=('enabled',) if self.draft.enabled[name] else ('disabled',))
        row=ttk.Frame(parent);row.pack(fill='x');self.toggle_button=ttk.Button(row,text='Disable',command=self.toggle);self.toggle_button.pack(side='left')
        for text,delta in (('Move up',-1),('Move down',1)):ttk.Button(row,text=text,command=lambda step=delta:self.move(step)).pack(side='right',padx=(6,0))
        editor=ttk.Frame(parent);editor.pack(fill='x',pady=(10,0));ttk.Label(editor,text='Default printer').pack(anchor='w')
        self.printer_value=tk.StringVar();self.printer_box=ttk.Combobox(editor,textvariable=self.printer_value,state='readonly');self.printer_box.pack(fill='x',pady=(4,8));self.printer_box.bind('<<ComboboxSelected>>',self.printer_changed)
        self.view.bind('<<TreeviewSelect>>',self.selection);self.view.bind('<ButtonPress-1>',self.press,add='+');self.view.bind('<B1-Motion>',self.drag);self.view.bind('<ButtonRelease-1>',lambda e:setattr(self,'dragged',None))
        self.view.bind('<space>',lambda e:(self.toggle(),'break')[-1]);self.view.bind('<Alt-Up>',lambda e:(self.move(-1),'break')[-1]);self.view.bind('<Alt-Down>',lambda e:(self.move(1),'break')[-1])
        self.view.selection_set(self.draft.order[0]);self.view.focus(self.draft.order[0]);self.selection()
    def selection(self,event=None):
        selected=self.view.selection()
        if not selected:return
        name=selected[0];self.selected=name;self.printer_value.set(self.printers.get(name,'') or 'Choose manually');self.refresh_printers(self.installed);enabled=self.draft.enabled[name]
        self.toggle_button.configure(style='EnableCategory.TButton' if enabled else 'DisableCategory.TButton',text='Enabled' if enabled else 'Disabled',state='disabled' if enabled and sum(self.draft.enabled.values())==1 else 'normal')
    def toggle(self):
        selected=self.view.selection()
        if not selected:return
        name=selected[0]
        try:self.draft.toggle(name)
        except InputError as exc:messagebox.showwarning('Categories',str(exc),parent=self.owner);return
        enabled=self.draft.enabled[name];self.view.item(name,values=('Enabled' if enabled else 'Disabled',self.printers.get(name,'') or 'Choose manually'),tags=('enabled',) if enabled else ('disabled',));self.selection()
    def move(self,delta):
        selected=self.view.selection()
        if not selected:return
        name=selected[0];index=self.draft.order.index(name)
        self.draft.move(name,index+delta);self.view.move(name,'',self.draft.order.index(name));self.view.see(name)
    def press(self,event):
        self.dragged=self.view.identify_row(event.y)
        if self.dragged:self.view.selection_set(self.dragged);self.view.focus(self.dragged)
    def drag(self,event):
        target=self.view.identify_row(event.y)
        if self.dragged and target and target!=self.dragged:
            index=self.draft.order.index(target);self.draft.move(self.dragged,index);self.view.move(self.dragged,'',index);self.view.see(self.dragged)
    def refresh_printers(self,printers):
        self.installed=list(printers);value=self.printer_value.get();items=['Choose manually']+self.installed
        if value and value not in items:items.append(value)
        self.printer_box.configure(values=items)
    def printer_changed(self,event=None):
        if not self.selected:return
        value=self.printer_value.get();self.printers[self.selected]='' if value=='Choose manually' else value
        self.view.set(self.selected,'printer',value)
    def snapshot(self):
        return {**self.draft.snapshot(),'printers':dict(self.printers)}
