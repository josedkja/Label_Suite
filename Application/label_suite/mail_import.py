"""Bounded local CSV/XLSX data import. No Excel, macros, links or formulas run."""
import csv
from dataclasses import dataclass
import io
from pathlib import PurePosixPath
import posixpath
import re
import unicodedata
import zipfile
from xml.etree import ElementTree as ET
from .security import local

MAX_FILE=20*1024*1024
MAX_XML=32*1024*1024
MAX_TOTAL=64*1024*1024
MAX_ROWS=2000
MAX_COLUMNS=64
MAX_CELL=4000
MAX_TEXT=4_000_000
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'

class ImportError(ValueError):pass

@dataclass(frozen=True)
class Table:
    headers:tuple
    rows:tuple
    numbers:tuple
    warnings:tuple=()


def _value(value):
    text=str(value or '').strip()
    if len(text)>MAX_CELL:raise ImportError('An import cell exceeds 4,000 characters.')
    return text


def _table(rows,numbers=None,warnings=()):
    meaningful=[(n,row) for n,row in zip(numbers or range(1,len(rows)+1),rows) if any(str(v).strip() for v in row)]
    if not meaningful:raise ImportError('The file contains no rows.')
    _,head=meaningful.pop(0)
    while head and not str(head[-1]).strip():head=head[:-1]
    headers=tuple(_value(v) for v in head)
    if not 1<=len(headers)<=MAX_COLUMNS or any(not v or len(v)>100 for v in headers) or len({v.casefold() for v in headers})!=len(headers):raise ImportError('Use unique nonempty column headers, up to 64 columns and 100 characters per header.')
    if len(meaningful)>MAX_ROWS:raise ImportError('Import up to 2,000 data rows at a time.')
    output=[];source=[];total=0
    for n,row in meaningful:
        if len(row)>len(headers) and any(str(v).strip() for v in row[len(headers):]):raise ImportError('A data row has more cells than the header.')
        cells=tuple(_value(row[i]) if i<len(row) else '' for i in range(len(headers)))
        total+=sum(len(v) for v in cells)
        if total>MAX_TEXT:raise ImportError('Imported text exceeds the memory limit.')
        output.append(cells);source.append(n)
    if not output:raise ImportError('No address rows were found below the headers.')
    return Table(headers,tuple(output),tuple(source),tuple(warnings))


def _path(path):
    path=local(path)
    if path.suffix.lower() not in ('.csv','.xlsx'):raise ImportError('Choose CSV or Excel .xlsx. Legacy .xls and macro-enabled files are not supported.')
    if not 0<path.stat().st_size<=MAX_FILE:raise ImportError('Choose a nonempty file no larger than 20 MB.')
    return path


def bounded_bytes(path):
    with path.open('rb') as stream:data=stream.read(MAX_FILE+1)
    if len(data)>MAX_FILE:raise ImportError('The input file exceeds 20 MB.')
    return data


def read_csv(path):
    data=bounded_bytes(_path(path))
    try:text=data.decode('utf-8-sig')
    except UnicodeDecodeError:
        try:text=data.decode('cp1252')
        except UnicodeDecodeError:raise ImportError('Save the CSV using UTF-8 encoding.') from None
    if '\0' in text:raise ImportError('Binary or UTF-16 CSV data is not supported. Save as CSV UTF-8.')
    try:
        dialect=csv.Sniffer().sniff(text[:8192],delimiters=',;\t')
    except csv.Error:dialect=csv.excel
    rows=[]
    try:
        for row in csv.reader(io.StringIO(text,newline=''),dialect):
            if len(rows)>MAX_ROWS+100:raise ImportError('The file exceeds the row limit.')
            if len(row)>MAX_COLUMNS:raise ImportError('The file exceeds the column limit.')
            rows.append(row)
    except csv.Error:raise ImportError('The CSV could not be parsed. Check quoting and delimiter consistency.') from None
    return _table(rows)

class Workbook:
    def __init__(self,path):
        self.path=_path(path);self.archive=zipfile.ZipFile(io.BytesIO(bounded_bytes(self.path)))
        try:
            infos=self.archive.infolist()
            if len(infos)>4096 or sum(i.file_size for i in infos)>MAX_TOTAL:raise ImportError('Excel archive exceeds import limits.')
            seen=set()
            for item in infos:
                p=PurePosixPath(item.filename)
                if p.is_absolute() or '..' in p.parts or '\\' in item.filename or item.flag_bits&1 or ((item.external_attr>>16)&0o170000) not in (0,0o100000,0o040000):raise ImportError('Unsafe Excel archive member.')
                if item.filename.casefold() in seen:raise ImportError('Duplicate Excel archive members are blocked.')
                seen.add(item.filename.casefold())
                if 'vbaproject' in item.filename.lower():raise ImportError('Macro-bearing workbooks are not supported.')
            types=self.xml('[Content_Types].xml')
            if any('macroEnabled' in str(e.get('ContentType','')) for e in types):raise ImportError('Macro-enabled Excel files are not supported.')
            book=self.xml('xl/workbook.xml');relationships=self.xml('xl/_rels/workbook.xml.rels')
            links={e.get('Id'):e for e in relationships};self.sheets={}
            for sheet in book.findall(NS+'sheets/'+NS+'sheet'):
                link=links.get(sheet.get(REL+'id'))
                if link is None or link.get('TargetMode')=='External':raise ImportError('External worksheet links are not followed.')
                target=link.get('Target','')
                if '\\' in target or ':' in target:raise ImportError('Unsafe worksheet path.')
                name=posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join('xl',target))
                if not name.startswith('xl/worksheets/') or '..' in PurePosixPath(name).parts:raise ImportError('Unexpected worksheet path.')
                self.sheets[sheet.get('name','')]=name
            if not self.sheets or len(self.sheets)>100:raise ImportError('No supported worksheet was found.')
        except BaseException:self.archive.close();raise
    def close(self):self.archive.close()
    def xml(self,name):
        try:info=self.archive.getinfo(name)
        except KeyError:raise ImportError('An expected Excel XML part is missing.') from None
        if info.file_size>MAX_XML:raise ImportError('Excel XML part exceeds its size limit.')
        parser=ET.XMLPullParser(events=('start','end'));root=None;count=0;depth=0;text=0;scanned=b'';size=0
        try:
            with self.archive.open(info) as stream:
                while True:
                    chunk=stream.read(4096)
                    if not chunk:break
                    size+=len(chunk)
                    if size>MAX_XML:raise ImportError('Excel XML part exceeds its size limit.')
                    scan=scanned+chunk
                    if b'\0' in chunk or b'<!DOCTYPE' in scan.upper() or b'<!ENTITY' in scan.upper():raise ImportError('DTD/entity or non-UTF-8 Excel XML is blocked.')
                    scanned=scan[-16:];parser.feed(chunk)
                    for action,element in parser.read_events():
                        if action=='start':
                            if root is None:root=element
                            count+=1;depth+=1
                            if count>200000 or depth>48 or len(element.attrib)>32:raise ImportError('Excel XML is too complex. Split the workbook into smaller files.')
                            text+=sum(len(k)+len(v) for k,v in element.attrib.items())
                        else:
                            depth-=1;text+=len(element.text or '')+len(element.tail or '')
                        if text>MAX_TEXT:raise ImportError('Excel XML text exceeds import limits.')
            parser.close()
            if root is None:raise ImportError('An Excel XML part is empty.')
            return root
        except ET.ParseError:raise ImportError('An Excel XML part is malformed.') from None
        except MemoryError:raise ImportError('Excel exceeds the available import memory. Split it into smaller files.') from None
    def read(self,name=None):
        name=name or next(iter(self.sheets))
        if name not in self.sheets:raise ImportError('Select a listed worksheet.')
        strings=[]
        if 'xl/sharedStrings.xml' in self.archive.namelist():
            total=0
            for item in self.xml('xl/sharedStrings.xml').findall(NS+'si'):
                value=_value(''.join(e.text or '' for e in item.iter(NS+'t')));total+=len(value)
                if len(strings)>=100000 or total>MAX_TEXT:raise ImportError('Shared text exceeds Excel import limits.')
                strings.append(value)
        formats={};styles=[]
        if 'xl/styles.xml' in self.archive.namelist():
            style=self.xml('xl/styles.xml')
            formats={e.get('numFmtId'):e.get('formatCode','') for e in style.findall(NS+'numFmts/'+NS+'numFmt')}
            styles=[e.get('numFmtId') for e in style.findall(NS+'cellXfs/'+NS+'xf')]
        rows=[];numbers=[];warnings=[];total=0
        for position,row in enumerate(self.xml(self.sheets[name]).findall(NS+'sheetData/'+NS+'row'),1):
            if len(rows)>MAX_ROWS+100:raise ImportError('Worksheet exceeds the row limit.')
            values={}
            for cell in row.findall(NS+'c'):
                match=re.fullmatch(r'([A-Z]+)([0-9]+)',cell.get('r',''))
                if not match:raise ImportError('Excel cell references are malformed.')
                column=0
                for c in match[1]:column=column*26+ord(c)-64
                column-=1
                if column>=MAX_COLUMNS:raise ImportError('Use at most 64 worksheet columns.')
                if column in values:raise ImportError('Duplicate worksheet cells are blocked.')
                if cell.find(NS+'f') is not None:
                    value='';warnings.append('A formula cell was ignored. Paste values into Excel before import if that field is needed.')
                elif cell.get('t')=='inlineStr':value=''.join(e.text or '' for e in cell.iter(NS+'t'))
                else:
                    value=cell.findtext(NS+'v','')
                    if cell.get('t')=='s':
                        try:
                            index=int(value)
                            if not 0<=index<len(strings):raise IndexError()
                            value=strings[index]
                        except (ValueError,IndexError):raise ImportError('Invalid Excel shared-string reference.') from None
                    elif cell.get('t')=='e':value=''
                    elif cell.get('t') in (None,'n'):
                        try:fmt=formats.get(styles[int(cell.get('s','0'))],'') if styles else ''
                        except (ValueError,IndexError):fmt=''
                        fmt=fmt.replace('\\','').replace(chr(34),'').split(';')[0]
                        if value.isdigit() and fmt in ('00000','00000-0000'):
                            value=value.zfill(5 if fmt=='00000' else 9)
                            if fmt=='00000-0000':value=value[:5]+'-'+value[5:]
                values[column]=_value(value);total+=len(values[column])
                if total>MAX_TEXT:raise ImportError('Imported text exceeds the memory limit.')
            number=int(row.get('r',str(position)))
            rows.append([values.get(i,'') for i in range(max(values,default=-1)+1)]);numbers.append(number)
        return _table(rows,numbers,dict.fromkeys(warnings))


def read(path,sheet=None):
    path=_path(path)
    if path.suffix.lower()=='.csv':return read_csv(path)
    try:book=Workbook(path)
    except zipfile.BadZipFile:raise ImportError('The file is not a valid Excel .xlsx workbook.') from None
    try:return book.read(sheet)
    finally:book.close()

FIELDS=('last_name','address','line2','city','state','zip')
ALIASES={'last_name':('last_name','lastname','family_name','familyname','surname','candidate_summary','candidate_name','student_name'),
'address':('address','address1','address_1','street_address','street','home_address','address_line_1'),
'line2':('line2','line_2','address2','address_2','address_line_2','apt','apartment'),
'city':('city','town'),'state':('state','st','province'),'zip':('zipcode','zip_code','zip','postal_code','postalcode')}

def header_key(value):return re.sub(r'[^a-z0-9]+','_',value.strip().lower()).strip('_')

def guess_mapping(headers):
    normalized={header_key(h):h for h in headers};mapping={}
    for field,aliases in ALIASES.items():mapping[field]=next((normalized[a] for a in aliases if a in normalized),'')
    mapping['full_name']=header_key(mapping['last_name']) in ('candidate_summary','candidate_name','student_name')
    return mapping


def family_name(value,full_name=False):
    value=value.strip()
    if '\n' in value or '\r' in value:raise ImportError('Review the family last name; multiline names are ambiguous.')
    if full_name:
        if value.count(',')==1:value=value.split(',',1)[0].strip()
        else:
            parts=value.split()
            if parts and parts[-1].rstrip('.').upper() in ('JR','SR','II','III','IV','V'):parts.pop()
            if len(parts)<2:raise ImportError('Review the family last name; the candidate name is incomplete.')
            value=parts[-1]
    return value


def parse_home_address(value):
    lines=[line.strip(' ,') for line in value.replace('\r\n','\n').replace('\r','\n').split('\n') if line.strip(' ,')]
    if not lines:return ('','','','','')
    match=re.fullmatch(r'(.+?),?\s+([A-Za-z]{2})\s+(\d{5}(?:-\d{4})?)(?:\s+(?:United States(?: of America)?|USA|US|U\.S\.A\.))?',lines[-1],re.I)
    if not match:return (lines[0],', '.join(lines[1:]),'','','')
    return (lines[0] if len(lines)>1 else '',', '.join(lines[1:-1]),match[1].rstrip(' ,'),match[2].upper(),match[3])

@dataclass
class FamilyLabel:
    row:int
    last_name:str=''
    address:str=''
    line2:str=''
    city:str=''
    state:str=''
    zip:str=''
    include:bool=True
    inferred:bool=False
    first_name:str=''
    def issues(self):
        issues=[]
        for key,label,limit in (('last_name','Last name',80),('address','Address',180),('line2','Line 2',180),('city','City',100),('state','State',2),('zip','ZIP code',10)):
            value=getattr(self,key).strip()
            if key!='line2' and not value:issues.append(label+' is required.')
            elif len(value)>limit or any(unicodedata.category(c) in ('Cc','Cf','Cs') for c in value):issues.append(label+' contains invalid or overly long text.')
        if self.last_name and (not any(unicodedata.category(c).startswith('L') for c in self.last_name) or any(not (unicodedata.category(c).startswith(('L','M')) or c in " -'’.") for c in self.last_name)):
            issues.append('Review the family last name; use name text only.')
        if self.state and not re.fullmatch('[A-Za-z]{2}',self.state.strip()):issues.append('Use a two-letter state abbreviation.')
        if self.zip and not re.fullmatch(r'\d{5}(?:-\d{4})?',self.zip.strip()):issues.append('Use a five-digit ZIP or ZIP+4.')
        return list(dict.fromkeys(issues))
    def text(self):
        problems=self.issues()
        if problems:raise ImportError(' '.join(problems))
        return '\n'.join(v for v in ('The '+self.last_name.strip()+' Family',self.address.strip(),self.line2.strip(),self.city.strip()+', '+self.state.strip().upper()+' '+self.zip.strip()) if v)


def labels(table,mapping):
    records=[]
    for row_number,cells in zip(table.numbers,table.rows):
        def get(key):
            column=mapping.get(key,'')
            return cells[table.headers.index(column)] if column in table.headers else ''
        inferred=bool(mapping.get('full_name'));name=get('last_name')
        try:name=family_name(name,inferred)
        except ImportError:name=''
        address,line2,city,state,postal=parse_home_address(get('address'))
        address=(address or get('address').splitlines()[0].strip()) if get('address') else ''
        # Dedicated columns override parts split from a combined home address.
        line2=get('line2') or line2;city=get('city') or city;state=get('state') or state;postal=get('zip') or postal
        if re.fullmatch(r'\d{4}',postal):postal=postal.zfill(5)
        if re.fullmatch(r'\d{9}',postal):postal=postal[:5]+'-'+postal[5:]
        first=''
        if inferred:
            candidate=get('last_name').strip()
            given=candidate.split(',',1)[1].strip() if candidate.count(',')==1 else candidate
            first=given.split()[0] if given.split() else ''
        else:
            first_column=next((h for h in table.headers if header_key(h) in ('first_name','candidate_first_name','student_first_name')),None)
            if first_column:first=cells[table.headers.index(first_column)].strip()
        # Display only; names are never written to diagnostic events.
        first=''.join(c for c in first if unicodedata.category(c) not in ('Cc','Cf','Cs'))[:80]
        records.append(FamilyLabel(row_number,name,address,line2,city,state.upper(),postal,True,inferred,first))
    return records
