"""Object alignment references and movement arrow orientation, independent of fonts."""
from pathlib import Path
from unittest.mock import patch
import sys,unittest
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.ui_helpers import alignment_icon,center_icon,direction_icon

class Raster:
    def __init__(self,master,width,height):self.width=width;self.height=height;self.pixels={}
    def put(self,color,to):
        left,top,right,bottom=to
        assert 0<=left<right<=self.width and 0<=top<bottom<=self.height
        for x in range(left,right):
            for y in range(top,bottom):self.pixels[x,y]=color

class AlignmentIcons(unittest.TestCase):
    def test_alignment_guides_show_the_actual_edge_or_center(self):
        with patch('label_suite.ui_helpers.tk.PhotoImage',Raster):
            for action,axis in (('left',4),('center',14),('right',24),('top',4),('middle',14),('bottom',24)):
                icon=alignment_icon(None,action);guide={xy for xy,color in icon.pixels.items() if color=='#2374ab'};blocks={xy for xy,color in icon.pixels.items() if color=='#173b63'}
                horizontal=action in ('left','center','right')
                self.assertEqual({xy[0 if horizontal else 1] for xy in guide},{axis});self.assertEqual(len(guide),22)
                # Unequal object bars share the guide edge/center instead of resembling paragraph lines.
                for cross in (8,18):
                    line={xy[0 if horizontal else 1] for xy in blocks if xy[1 if horizontal else 0]==cross}
                    if action in ('left','top'):self.assertEqual(min(line),axis+1)
                    elif action in ('right','bottom'):self.assertEqual(max(line),axis-1)
                    else:self.assertEqual((min(line)+max(line)+1)/2,axis)
    def test_direction_arrows_are_exact_rotations_and_center_has_square_and_dot(self):
        with patch('label_suite.ui_helpers.tk.PhotoImage',Raster):
            up=set(direction_icon(None,'up').pixels)
            self.assertEqual(set(direction_icon(None,'down').pixels),{(27-x,27-y) for x,y in up});self.assertEqual(set(direction_icon(None,'left').pixels),{(y,27-x) for x,y in up});self.assertEqual(set(direction_icon(None,'right').pixels),{(27-y,x) for x,y in up})
            center=center_icon(None);self.assertIn((14,14),center.pixels);self.assertIn((5,5),center.pixels);self.assertNotIn((8,8),center.pixels)
    def test_unknown_icon_actions_are_rejected(self):
        for factory in (alignment_icon,direction_icon):
            with self.assertRaises(ValueError):factory(None,'unknown')

if __name__=='__main__':unittest.main()
