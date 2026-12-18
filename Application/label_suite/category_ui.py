"""One draft list for category order and visibility; changes apply on Save."""
import tkinter as tk
from tkinter import ttk,messagebox
from .model import category_order,visible_categories,InputError
from .label_stock import LABEL_STOCKS,stock_name,printer_for
from .security import restore_defaults

SAVED_UNAVAILABLE="Saved printer unavailable"

def printer_caption(value):
    return SAVED_UNAVAILABLE if value.startswith("queue-v1:") else value or "Choose manually"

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
        self.stocks={category:stock_name(settings,category) for category in self.draft.order}
        self.designer_printers=dict(settings.get('designer_printers',{}))
        self.style=ttk.Style(parent);self.style.configure('Category.Treeview',rowheight=28);self.style.map('Category.Treeview',background=[('selected','#e5edf5')])
        self.view=ttk.Treeview(parent,style='Category.Treeview',columns=('status','printer','stock'),show='tree headings',selectmode='browse',height=7)
        self.view.heading('#0',text='Category');self.view.column('#0',width=200,minwidth=140)
        self.view.heading('status',text='Status');self.view.column('status',width=115,minwidth=105,stretch=False)
        self.view.heading('printer',text='Default printer');self.view.column('printer',width=300,minwidth=160)
        self.view.heading('stock',text='Default label size');self.view.column('stock',width=150,minwidth=130)
        self.view.tag_configure('enabled',foreground='#22804a');self.view.tag_configure('disabled',foreground='#b42318');self.view.pack(fill='x',pady=(0,10))
        for name in self.draft.order:self.view.insert('', 'end',iid=name,text='≡  '+name,values=self.row_values(name),tags=('enabled',) if self.draft.enabled[name] else ('disabled',))
        row=ttk.Frame(parent);row.pack(fill='x');self.toggle_button=ttk.Button(row,text='Disable',command=self.toggle);self.toggle_button.pack(side='left')
        for text,delta in (('Move up',-1),('Move down',1)):ttk.Button(row,text=text,command=lambda step=delta:self.move(step)).pack(side='right',padx=(6,0))
        editor=ttk.Frame(parent);editor.pack(fill='x',pady=(10,0));editor.columnconfigure(0,weight=2);editor.columnconfigure(1,weight=1)
        self.printer_label=ttk.Label(editor,text='Default printer');self.printer_label.grid(row=0,column=0,sticky='w');ttk.Label(editor,text='Default label size').grid(row=0,column=1,sticky='w',padx=(12,0))
        self.printer_value=tk.StringVar();self.printer_box=ttk.Combobox(editor,textvariable=self.printer_value,state='readonly');self.printer_box.grid(row=1,column=0,sticky='ew',pady=(4,8));self.printer_box.bind('<<ComboboxSelected>>',self.printer_changed)
        self.stock_value=tk.StringVar();self.stock_box=ttk.Combobox(editor,textvariable=self.stock_value,state='readonly',width=18);self.stock_box.grid(row=1,column=1,sticky='ew',padx=(12,0),pady=(4,8));self.stock_box.bind('<<ComboboxSelected>>',self.stock_changed)
        self.designer_section=ttk.LabelFrame(parent,text='Label Designer — printers by label size',padding=10);self.designer_section.columnconfigure(1,weight=1);self.designer_choices={}
        for index,stock in enumerate(LABEL_STOCKS['Label Designer']):
            ttk.Label(self.designer_section,text=stock.replace(' x ',' × ')).grid(row=index,column=0,sticky='w',padx=(0,12),pady=4)
            variable=tk.StringVar(value=printer_caption(self.designer_printers.get(stock,'')))
            if stock not in self.designer_printers:variable.set('Use category default')
            box=ttk.Combobox(self.designer_section,textvariable=variable,state='readonly');box.grid(row=index,column=1,sticky='ew',pady=4)
            box.bind('<<ComboboxSelected>>',lambda event,size=stock:self.designer_printer_changed(size));self.designer_choices[stock]=(variable,box)
        self.view.bind('<<TreeviewSelect>>',self.selection);self.view.bind('<ButtonPress-1>',self.press,add='+');self.view.bind('<B1-Motion>',self.drag);self.view.bind('<ButtonRelease-1>',lambda e:setattr(self,'dragged',None))
        self.view.bind('<space>',lambda e:(self.toggle(),'break')[-1]);self.view.bind('<Alt-Up>',lambda e:(self.move(-1),'break')[-1]);self.view.bind('<Alt-Down>',lambda e:(self.move(1),'break')[-1])
        self.view.selection_set(self.draft.order[0]);self.view.focus(self.draft.order[0]);self.selection()
    def selection(self,event=None):
        selected=self.view.selection()
        if not selected:return
        name=selected[0];self.selected=name;self.printer_value.set(printer_caption(self.printers.get(name,'')));self.refresh_printers(self.installed);enabled=self.draft.enabled[name]
        self.printer_label.configure(text='Category default printer' if name=='Label Designer' else 'Default printer')
        if name=='Label Designer':self.designer_section.pack(fill='x',pady=(10,0))
        else:self.designer_section.pack_forget()
        self.stock_box.configure(values=LABEL_STOCKS[name],state='readonly' if len(LABEL_STOCKS[name])>1 else 'disabled');self.stock_value.set(self.stocks[name])
        self.style.map('Category.Treeview',foreground=[('selected','#22804a' if enabled else '#b42318')])
        self.toggle_button.configure(style='EnableCategory.TButton' if enabled else 'DisableCategory.TButton',text='✓ Enabled' if enabled else 'Disabled',state='disabled' if enabled and sum(self.draft.enabled.values())==1 else 'normal')
    def toggle(self):
        selected=self.view.selection()
        if not selected:return
        name=selected[0]
        try:self.draft.toggle(name)
        except InputError as exc:messagebox.showwarning('Categories',str(exc),parent=self.owner);return
        enabled=self.draft.enabled[name];self.view.item(name,values=self.row_values(name),tags=('enabled',) if enabled else ('disabled',));self.selection()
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
        self.installed=list(printers)
        resolved=restore_defaults({'printers':self.printers,'designer_printers':self.designer_printers},self.installed,keep_missing=True)
        changed=resolved['printers']!=self.printers or resolved['designer_printers']!=self.designer_printers
        self.printers=resolved['printers'];self.designer_printers=resolved['designer_printers']
        value=printer_caption(self.printers.get(self.selected,''))
        items=['Choose manually']+self.installed
        if value not in items:items.append(value)
        self.printer_box.configure(values=items);self.printer_value.set(value)
        for stock,(variable,box) in self.designer_choices.items():
            value=printer_caption(self.designer_printers[stock]) if stock in self.designer_printers else 'Use category default'
            choices=['Use category default','Choose manually']+self.installed
            if value not in choices:choices.append(value)
            box.configure(values=choices);variable.set(value)
        if changed:
            for name in self.draft.order:self.view.item(name,values=self.row_values(name))

    def printer_changed(self,event=None):
        if not self.selected:return
        value=self.printer_value.get()
        if value==SAVED_UNAVAILABLE:return
        self.printers[self.selected]='' if value=='Choose manually' else value
        self.view.item(self.selected,values=self.row_values(self.selected))
    def designer_printer_changed(self,stock):
        value=self.designer_choices[stock][0].get()
        if value==SAVED_UNAVAILABLE:return
        if value=='Use category default':self.designer_printers.pop(stock,None)
        else:self.designer_printers[stock]='' if value=='Choose manually' else value
        self.view.item('Label Designer',values=self.row_values('Label Designer'))
    def stock_changed(self,event=None):
        value=self.stock_value.get()
        if self.selected and value in LABEL_STOCKS[self.selected]:self.stocks[self.selected]=value;self.view.item(self.selected,values=self.row_values(self.selected))
    def row_values(self,name):
        default=printer_for({'printers':self.printers,'designer_printers':self.designer_printers},name,self.stocks[name])
        return ('✓ Enabled' if self.draft.enabled[name] else 'Disabled',printer_caption(default),self.stocks[name])
    def snapshot(self):
        return {**self.draft.snapshot(),'printers':dict(self.printers),'stocks':dict(self.stocks),'designer_printers':dict(self.designer_printers)}
