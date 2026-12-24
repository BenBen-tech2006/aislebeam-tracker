import os, sys
os.environ.setdefault('RESCUE_WORK','/tmp/rescue-spec'); os.environ.setdefault('PATTERN_ZIP','/mnt/project-files/pattern_g2_butler-v9g07.zip')
YK='/home/user/cmp/yk/tools/rescue-spec'
sys.path[:0]=[os.path.dirname(os.path.abspath(__file__)),YK,YK+'/sim_core']
