import sys,warnings;warnings.filterwarnings('ignore')
from gerbonara import GerberFile,ExcellonFile
from gerbonara.utils import MM
D='/home/user/gb33/Fabrication_Outputs/g/AisleBeam5G_Node'
B=((24.6,0),(142.0,122.0))
for k in ['GTL','GBL','GTS','GBS','GTO','GBO','GKO']:
    g=GerberFile.open(f'{D}.{k}');print(k,g.bounding_box(MM));open(f'/home/user/gbt/{k}.svg','w').write(str(g.to_svg(fg='white',bg='black',arg_unit=MM,force_bounds=B)))
for k in ['RoundHoles-Plated','RoundHoles-NonPlated','SlotHoles-Plated']:
    g=ExcellonFile.open(f'{D}-{k}.TXT');print(k,g.bounding_box(MM),len(g.objects));open(f'/home/user/gbt/{k}.svg','w').write(str(g.to_svg(fg='white',bg='black',arg_unit=MM,force_bounds=B)))
