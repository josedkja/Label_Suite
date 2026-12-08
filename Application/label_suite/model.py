"""Pure input models. Identifiers remain strings; ambiguity fails closed."""
from dataclasses import dataclass, asdict
from datetime import date
import re

EMAIL = re.compile(r'[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}', re.I)
NAME = re.compile(r'^\s*(?:student\s+)?name\s*[:=]\s*(.*?)\s*$', re.I)
HEADER = re.compile(r'^\s*(broken|missing|old|previous|original|replacement|new)\s+(?:device|computer|laptop|chromebook)\s*:?\s*$', re.I)
FIELD = re.compile(r'^\s*(?:(replacement|new|broken|missing|old)\s+)?(?:device\s+)?(SN|S/N|serial(?:\s+number)?|TAG|asset\s+tag|tag\s+number)\s*[:=#\-]\s*(\S*)\s*$', re.I)

class InputError(ValueError):
    pass

def normalize(text):
    if len(text) > 65535:
        raise InputError('Paste one record, under 65,535 characters.')
    return text.replace('\r\n', '\n').replace('\r', '\n').replace('\xa0', ' ')

def clean_name(text):
    text = EMAIL.sub('', text)
    text = re.sub(r'^\s*(?:student\s+)?name\s*[:=]\s*', '', text, flags=re.I)
    text = re.sub(r'\b(?:student\s+)?email\s*[:=]?', '', text, flags=re.I)
    text = ' '.join(text.strip(' \t|;,:-<>[]()').split())
    words = text.split()
    if not 1 <= len(words) <= 8:
        return ''
    if any(not any(c.isalpha() for c in w) or any(not (c.isalpha() or c in "'’.-") for c in w) for w in words):
        return ''
    return text

def identity(text):
    # Browser file-input placeholders can accompany a copied student identity.
    # Ignore exact standalone UI text only; other possible names still conflict.
    lines = [line for line in normalize(text).splitlines()
             if ' '.join(line.split()).casefold() not in ('no file chosen','no file selected')]
    emails = {m.group().casefold(): m.group() for m in EMAIL.finditer('\n'.join(lines))}
    if len(emails) > 1:
        raise InputError('More than one student email was found. Paste only one student.')
    email = next(iter(emails.values()), '')
    explicit = []
    for line in lines:
        m = NAME.match(line)
        if m:
            candidate = clean_name(m.group(1))
            if m.group(1).strip() and not candidate:
                raise InputError('Review the student Name field.')
            if candidate:
                explicit.append(candidate)
    if len({n.casefold() for n in explicit}) > 1:
        raise InputError('Conflicting student names were found. Paste only one student.')
    name = explicit[0] if explicit else ''
    if not name and email:
        for line in lines:
            if email.casefold() in line.casefold():
                name = clean_name(line)
                break
    candidates = []
    for i,line in enumerate(lines):
        if HEADER.match(line) or FIELD.match(line) or re.match(r'^\s*(email|grade|name)\s*[:=]',line,re.I):
            continue
        candidate=clean_name(line)
        if candidate:candidates.append(candidate)
    if name and any(candidate.casefold()!=name.casefold() for candidate in candidates):
        raise InputError('Conflicting possible names were found. Paste only one student.')
    if not name:
        if len({n.casefold() for n in candidates})>1:
            raise InputError('Multiple possible names were found. Use a single Name: field.')
        name=candidates[0] if candidates else ''
    return name, email

@dataclass
class Student:
    name: str = ''
    email: str = ''
    incident: str = 'Broken'
    old_serial: str = ''
    old_tag: str = ''
    serial: str = ''
    tag: str = ''

    def text(self):
        return f'Name: {self.name}\nEmail: {self.email}\n\n{self.incident} Device:\nSN: {self.old_serial}\nTAG: {self.old_tag}\n\nReplacement Device:\nSN: {self.serial}\nTAG: {self.tag}'

    def label(self, today=None):
        today = today or date.today()
        if not clean_name(self.name) or not EMAIL.fullmatch(self.email):
            raise InputError('Enter one student name and a valid email.')
        years = set(re.findall(r'20\d{2}', self.email.split('@')[0]))
        if len(years) != 1:
            raise InputError('The student email must contain one graduation year, such as 2031.')
        start = today.year if today.month >= 8 else today.year - 1
        grade = 13 + start - int(next(iter(years)))
        if not 0 <= grade <= 12:
            raise InputError('Graduation year is outside the supported grades.')
        if not self.serial or not self.tag or any(c.isspace() for c in self.serial + self.tag):
            raise InputError('Enter one replacement SN and TAG, without spaces.')
        return (self.name, self.email, 'Kindergarten' if grade == 0 else f'Grade {grade}', self.serial, self.tag)

def parse_student(text):
    text = normalize(text)
    result = Student()
    result.name, result.email = identity(text)
    section = 'unassigned'
    values = {}
    for line in text.splitlines():
        h = HEADER.match(line)
        if h:
            kind = h[1].lower()
            section = 'replacement' if kind in ('replacement', 'new') else 'old'
            if kind == 'missing':
                result.incident = 'Missing'
            continue
        m = FIELD.match(line)
        if not m:
            continue
        kind, key, value = m.groups()
        target = section
        if kind:
            target = 'replacement' if kind.lower() in ('replacement', 'new') else 'old'
            if kind.lower() == 'missing':
                result.incident = 'Missing'
        key = 'serial' if key.lower().startswith(('sn', 's/n', 'serial')) else 'tag'
        record = (target, key)
        if record in values:
            raise InputError('Repeated device fields were found. Review the device headings.')
        values[record] = value
    for key in ('serial', 'tag'):
        if ('unassigned', key) in values and ('replacement', key) in values:
            raise InputError('Unassigned and replacement fields conflict. Use explicit device headings.')
        setattr(result, 'old_' + key, values.get(('old', key), ''))
        setattr(result, key, values.get(('replacement', key), values.get(('unassigned', key), '')))
    return result

def address(text):
    lines = [' '.join(x.split()) for x in normalize(text).splitlines() if x.strip()]
    aliases = {'name':'recipient','full name':'recipient','street':'street1','street address':'street1','address':'street1','address1':'street1','address 1':'street1','address line 1':'street1','address2':'street2','address 2':'street2','address line 2':'street2','zip code':'zip','postal code':'zip'}
    known = {'recipient','company','street1','street2','city','state','zip','country'}
    keyed = any(re.match(r'^(recipient|full name|name|company|street|address|city|state|zip|postal code|country)\b.*:', l, re.I) for l in lines)
    if not keyed:
        return '\n'.join(lines)
    fields = {}
    for line in lines:
        if ':' not in line:
            raise InputError('Mixed address formats. Edit the label text as a plain address block.')
        key, value = line.split(':', 1)
        key = aliases.get(key.lower().strip(), key.lower().strip())
        value = value.strip()
        if key not in known or (key in fields and fields[key] != value):
            raise InputError('Unknown or conflicting address fields.')
        fields[key] = value
    locality = ', '.join(filter(None, (fields.get('city'), fields.get('state'))))
    locality = ' '.join(filter(None, (locality, fields.get('zip'))))
    return '\n'.join(filter(None, [fields.get(k, '') for k in ('recipient','company','street1','street2')] + [locality, fields.get('country','')]))

def category_order(values):
    from . import CATEGORIES
    default = list(CATEGORIES)
    if isinstance(values,list):values=['Label Designer' if value=='2×1 Label Editor' else value for value in values]
    if not isinstance(values, list) or not 4<=len(values)<=len(default) or any(not isinstance(v,str) for v in values) or len(set(values)) != len(values) or any(v not in default for v in values):
        return default
    return values + [v for v in default if v not in values]


def visible_categories(settings):
    """Preserve order and never allow a malformed saved file to hide every view."""
    order=category_order(settings.get('order',[]))
    enabled=settings.get('enabled',{})
    if not isinstance(enabled,dict):enabled={}
    return [name for name in order if enabled.get(name,True) is not False] or order[:1]
