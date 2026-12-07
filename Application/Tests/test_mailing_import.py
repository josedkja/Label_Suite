from pathlib import Path
import csv
import io
import json
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import mail_import as m
from label_suite.render import ImageSequence

class MailImports(unittest.TestCase):
    def csv(self,folder,headers,rows):
        path=Path(folder)/'addresses.csv'
        with path.open('w',encoding='utf-8-sig',newline='') as stream:
            w=csv.writer(stream);w.writerow(headers);w.writerows(rows)
        return path
    def test_candidate_summary_and_multiline_address(self):
        with tempfile.TemporaryDirectory() as folder:
            p=self.csv(folder,['Candidate summary','Home address','Parent Names'],[['Student Example','123 Example Road\n\nExampletown, NY 01234 United States','Other Parent'],['Student Sample','44 Sample Lane\nApt 7\nExampletown, FL 33333 United States','Other Parent']])
            table=m.read(p);records=m.labels(table,m.guess_mapping(table.headers))
            self.assertEqual(records[0].text(),'The Example Family\n123 Example Road\nExampletown, NY 01234')
            self.assertEqual(records[1].text(),'The Sample Family\n44 Sample Lane\nApt 7\nExampletown, FL 33333')
    def test_dedicated_columns_preserve_compound_name_and_postal(self):
        with tempfile.TemporaryDirectory() as folder:
            p=self.csv(folder,['Last_Name','Address','Line 2','City','St','ZipCode'],[['De la Cruz','12 Example Ave','','Exampletown','ny','01234-5678']])
            table=m.read(p);record=m.labels(table,m.guess_mapping(table.headers))[0]
            self.assertEqual(record.last_name,'De la Cruz');self.assertEqual(record.zip,'01234-5678');self.assertEqual(len(record.text().splitlines()),3)
    def test_missing_data_flagged_and_can_be_corrected(self):
        row=m.FamilyLabel(2,'Example','1 Example Way','','','','')
        self.assertIn('City is required.',row.issues())
        with self.assertRaises(m.ImportError):row.text()
        row.city='Exampletown';row.state='NY';row.zip='01234';self.assertFalse(row.issues())
    def test_name_comma_suffix_and_ambiguous_empty(self):
        self.assertEqual(m.family_name('Example, Student',True),'Example');self.assertEqual(m.family_name('Student Example Jr.',True),'Example')
        with self.assertRaises(m.ImportError):m.family_name('Student',True)
        with self.assertRaises(m.ImportError):m.family_name('Student Example\nOther Person',True)
    def test_bad_headers_and_malformed_row_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            for headers,rows in [(['Name','Name'],[['A','B']]),(['Last_Name','Address'],[['A','B','extra']])]:
                with self.assertRaises(m.ImportError):m.read(self.csv(folder,headers,rows))
    def test_local_symlink_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);real=self.csv(base,['Last_Name','Address'],[['Example','1 Example Lane']]);link=base/'linked.csv'
            try:link.symlink_to(real)
            except (OSError,NotImplementedError):self.skipTest('Links unavailable')
            with self.assertRaises(ValueError):m.read(link)
    def workbook(self,folder,sheet,shared=None,styles=None,extra=None):
        path=Path(folder)/'addresses.xlsx'
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            z.writestr('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Families" sheetId="1" r:id="rId1"/></sheets></workbook>')
            z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
            z.writestr('xl/worksheets/sheet1.xml',sheet)
            if shared:z.writestr('xl/sharedStrings.xml',shared)
            if styles:z.writestr('xl/styles.xml',styles)
            for n,d in (extra or {}).items():z.writestr(n,d)
        return path
    def sheet(self,rows):return '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+rows+'</sheetData></worksheet>'
    def inline(self,column,row,text):return f'<c r="{column}{row}" t="inlineStr"><is><t>{text}</t></is></c>'
    def test_xlsx_inline_strings_and_zip_number_format(self):
        with tempfile.TemporaryDirectory() as folder:
            headers=['Last_Name','Address','City','State','ZipCode'];row1='<row r="1">'+''.join(self.inline(chr(65+i),1,v) for i,v in enumerate(headers))+'</row>'
            row2='<row r="2">'+''.join(self.inline(chr(65+i),2,v) for i,v in enumerate(['Example','12 Example Ave','Exampletown','NY']))+'<c r="E2" s="1"><v>1234</v></c></row>'
            styles='<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts><numFmt numFmtId="164" formatCode="00000"/></numFmts><cellXfs><xf numFmtId="0"/><xf numFmtId="164"/></cellXfs></styleSheet>'
            table=m.read(self.workbook(folder,self.sheet(row1+row2),styles=styles));record=m.labels(table,m.guess_mapping(table.headers))[0]
            self.assertEqual(record.zip,'01234');self.assertIn('The Example Family',record.text())
    def test_formula_cells_are_ignored_not_evaluated(self):
        with tempfile.TemporaryDirectory() as folder:
            sheet=self.sheet('<row r="1">'+self.inline('A',1,'Last_Name')+self.inline('B',1,'Address')+'</row><row r="2">'+self.inline('A',2,'Example')+'<c r="B2"><f>HYPERLINK("https://example.com")</f><v>cached</v></c></row>')
            table=m.read(self.workbook(folder,sheet));self.assertEqual(table.rows[0][1],'');self.assertTrue(table.warnings)
    def test_dtd_and_macro_payloads_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            for sheet,extra in [('<!DOCTYPE x [<!ENTITY a "x">]>'+self.sheet(''),{}),(self.sheet(''),{'xl/vbaProject.bin':b'not executed'})]:
                with self.assertRaises(m.ImportError):m.read(self.workbook(folder,sheet,extra=extra))
    def test_external_sheet_relationship_not_followed(self):
        with tempfile.TemporaryDirectory() as folder:
            p=self.workbook(folder,self.sheet(''))
            with zipfile.ZipFile(p) as z:items={n:z.read(n) for n in z.namelist()}
            items['xl/_rels/workbook.xml.rels']=b'<Relationships><Relationship Id="rId1" Target="https://example.com/sheet.xml" TargetMode="External"/></Relationships>'
            with zipfile.ZipFile(p,'w') as z:
                for n,d in items.items():z.writestr(n,d)
            with self.assertRaises(m.ImportError):m.read(p)
    def test_plain_export_formula_text_is_not_executed(self):
        record=m.FamilyLabel(2,'Example','1 Example Street','','Exampletown','NY','01234')
        self.assertTrue(record.text().startswith('The Example Family'))
        record.address='Address\nInjected';self.assertTrue(record.issues())
    def test_lazy_pages_do_not_render_a_batch_in_advance(self):
        render=Mock(side_effect=lambda text:'image:'+text);pages=ImageSequence(('a','b','c'),render)
        self.assertEqual(len(pages),3);render.assert_not_called();iterator=iter(pages);self.assertEqual(next(iterator),'image:a');self.assertEqual(render.call_count,1)

    def test_xlsx_shared_strings_are_read_as_text(self):
        with tempfile.TemporaryDirectory() as folder:
            values=['Last_Name','Address','City','State','ZipCode','Example','12 Example Ave','Exampletown','NY','01234']
            shared='<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'+''.join('<si><t>'+v+'</t></si>' for v in values)+'</sst>'
            rows=''.join('<row r="'+str(r)+'">'+''.join('<c r="'+chr(65+c)+str(r)+'" t="s"><v>'+str((r-1)*5+c)+'</v></c>' for c in range(5))+'</row>' for r in (1,2))
            table=m.read(self.workbook(folder,self.sheet(rows),shared=shared));record=m.labels(table,m.guess_mapping(table.headers))[0]
            self.assertEqual(record.zip,'01234');self.assertFalse(record.issues())
    def test_invalid_shared_string_index_is_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            shared='<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Last_Name</t></si></sst>'
            with self.assertRaises(m.ImportError):m.read(self.workbook(folder,self.sheet('<row r="1"><c r="A1" t="s"><v>-1</v></c></row>'),shared=shared))
    def test_excluded_incomplete_rows_do_not_block_other_labels(self):
        from label_suite.mail_batch_ui import MailingBatch
        batch=object.__new__(MailingBatch)
        good=m.FamilyLabel(2,'Example','1 Example Street','','Exampletown','NY','01234')
        bad=m.FamilyLabel(3,include=False);batch.records=[good,bad]
        self.assertEqual(batch.texts(),(good.text(),));bad.include=True
        with self.assertRaises(m.ImportError):batch.texts()
    def test_non_name_candidate_suffix_cannot_print_as_family(self):
        row=m.FamilyLabel(2,'(2)','1 Example Way','','Exampletown','NY','01234')
        self.assertTrue(row.issues())
