"""Chuẩn bị dữ liệu dùng chung (chạy 1 lần, ~1 phút): dò tia, bản đồ cell trần (O.npy), bản đồ 7 beam lý tưởng (Bi.npy), 16 quỹ đạo 30 AGV."""
import os, subprocess, sys, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
os.makedirs(WORK,exist_ok=True)
subprocess.check_call([sys.executable,HERE+'/chan.py'])
sys.path.insert(0,HERE)
from lib import omni, beams_ideal, S7
np.save(WORK+'/O.npy',omni()); np.save(WORK+'/Bi.npy',beams_ideal(S7))
ps=[subprocess.Popen([sys.executable,HERE+'/sim_core/gen_traj.py',str(s)],stdout=subprocess.DEVNULL) for s in range(1,17)]
[p.wait() for p in ps]
