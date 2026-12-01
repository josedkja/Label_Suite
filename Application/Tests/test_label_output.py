import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.windows import Pixels,draw_pixels,mono_bitmap
from label_suite.app import Suite
from label_suite.model import Student

class Output(unittest.TestCase):
    def test_thermal_pixels_are_binary_and_keep_white_background(self):
        source=Pixels(3,1,bytes((255,255,255,0,100,100,100,255,210,210,210,255)))
        result=source.thermal()
        self.assertTrue(result.monochrome)
        self.assertEqual(result.bgra,bytes((255,255,255,255,0,0,0,255,255,255,255,255)))
    def test_thermal_print_disables_halftone_color_keeps_it(self):
        modes=[]
        api=SimpleNamespace(SetStretchBltMode=lambda dc,mode:modes.append(mode),StretchDIBits=lambda *args:1)
        image=Pixels(1,1,bytes((255,255,255,255)))
        draw_pixels(api,1,image.thermal(),0,0,1,1);draw_pixels(api,1,image,0,0,1,1)
        self.assertEqual(modes,[3,4])
    def test_missing_student_fields_and_graduation_year_are_listed(self):
        value=lambda text:SimpleNamespace(get=lambda:text)
        ui=SimpleNamespace(current='Student Device',student_model=lambda:Student('Student Alpha','alpha@example.com'),problem='',queue_name=value(''),installed=[],copies=value(2))
        result=Suite.required_issues(ui)
        self.assertIn('Replacement SN is required.',result);self.assertIn('Replacement TAG is required.',result)
        self.assertTrue(any('graduation year' in item for item in result));self.assertIn('Select an installed Windows printer.',result)
    def test_docu_lists_both_missing_fields(self):
        value=lambda text:SimpleNamespace(get=lambda:text)
        ui=SimpleNamespace(current='Docu Cam',serial=value(''),location=value(''),queue_name=value('Installed'),installed=['Installed'],copies=value(1))
        self.assertEqual(Suite.required_issues(ui),['Docu Cam serial number is required.','Docu Cam location is required.'])

    def test_one_bit_rows_have_white_padding_and_correct_polarity(self):
        image=Pixels(3,2,bytes((0,0,0,255,255,255,255,255,0,0,0,255))*2,True)
        self.assertEqual(mono_bitmap(image),bytes((0x5f,255,255,255))*2)
    def test_blank_one_bit_label_is_entirely_white(self):
        self.assertEqual(mono_bitmap(Pixels(406,203,b'\xff'*(406*203*4),True)),b'\xff'*(52*203))
