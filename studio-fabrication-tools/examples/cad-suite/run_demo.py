#!/usr/bin/env python3
"""Reproduce five CAD tools using only synthetic, known geometry."""
import argparse,json,subprocess,sys,math
from pathlib import Path
import ezdxf
ROOT=Path(__file__).resolve().parents[2]
SK=ROOT/'skills'
def dump(out,name,data):
 p=out/name;p.write_text(json.dumps(data,indent=2),encoding='utf-8');return p
def call(skill,script,*args,expect=0):
 p=subprocess.run([sys.executable,str(SK/skill/'scripts'/script),*map(str,args)],capture_output=True,text=True)
 if p.returncode!=expect:raise RuntimeError(f'{skill}: expected exit {expect}, got {p.returncode}\n{p.stdout}\n{p.stderr}')
 return p
def box(x,y,w,h):return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--out',type=Path,required=True);o=a.parse_args().out
 if o.exists() and any(o.iterdir()):raise SystemExit('Choose a new or empty output directory.')
 o.mkdir(parents=True,exist_ok=True)
 # 1 and 2: exact synthetic floor assembly, then numeric typology, then deliberately overlapping placement.
 floor={'units':'m','shell':{'outer':box(0,0,20,10)},'corridors':[{'id':'hall','outer':box(0,4,20,2)}],
 'cores':[{'id':'core','outer':box(16,0,4,4)}],'templates':[{'id':'U','outer':box(0,0,5,4),'doors':[{'id':'entry','segment':[[1,4],[2,4]],'connect_to':'hall'}]}],
 'placements':[{'id':f'U{i+1}','template':'U','origin':p,'rotation_deg':r}for i,(p,r)in enumerate([([0,0],0),([5,0],0),([5,10],180),([10,10],180)])]}
 fp=dump(o,'floor.json',floor)
 call('typical-floor-assembler','assemble.py',fp,'--output',o/'floor-report.json','--svg',o/'floor.svg','--dxf',o/'floor.dxf','--semantic',o/'floor-semantic.json')
 call('floorplan-typology-analyzer','analyze.py',o/'floor-semantic.json','--output',o/'typology-report.json')
 f=json.loads((o/'floor-report.json').read_text());t=json.loads((o/'typology-report.json').read_text())
 assert f['valid'] and abs(f['shell_area']-200)<1e-7 and abs(f['covered_area']-136)<1e-7 and len(t['door_links'])==4 and all(x['valid_geometry']for x in t['door_links'])
 floor['placements'].append({'id':'overlap','template':'U','origin':[0,0],'rotation_deg':0})
 bad=dump(o,'floor-conflict.json',floor)
 call('typical-floor-assembler','assemble.py',bad,'--output',o/'floor-conflict-report.json','--svg',o/'floor-conflict.svg',expect=1)
 assert not json.loads((o/'floor-conflict-report.json').read_text())['valid']
 # 3: same model in metres and mm, known rotation+translation. 100mm jamb revision remains.
 old=[((0,0),(6000,0)),((6000,0),(6000,8000)),((6000,8000),(0,8000)),((0,8000),(0,0)),((900,0),(900,200)),((0,8000),(6000,8000)),((0,8000),(6000,8000))]
 def inv(p):return ((p[1]-2000)/1000,(10000-p[0])/1000)
 def dwg(path,lines,new=False):
  d=ezdxf.new('R2010');d.units=6 if new else 4;d.layers.new('WALL');m=d.modelspace()
  for x,y in lines:
   if new:x,y=inv(y),inv(x)
   m.add_line(x,y,dxfattribs={'layer':'WALL'})
  d.saveas(path)
 dwg(o/'old-mm.dxf',old)
 dwg(o/'equivalent-m.dxf',list(reversed(old)),True)
 changed=old.copy();changed[4]=((1000,0),(1000,200));dwg(o/'revision-m.dxf',list(reversed(changed)),True)
 anch=[(0,0),(6000,0),(0,8000)];chk=(6000,8000)
 reg=dump(o,'registration.json',{'new_units':'m','anchors':[{'old':p,'new':inv(p)}for p in anch],'check_points':[{'old':chk,'new':inv(chk)}]})
 common=['--units','mm','--registration',reg,'--registration-tolerance','.001','--tolerance','.01','--modified-distance','150','--strict']
 call('cad-drawing-diff','diff.py',o/'old-mm.dxf',o/'equivalent-m.dxf',*common,'--output',o/'diff-equal.json','--svg',o/'diff-equal.svg')
 call('cad-drawing-diff','diff.py',o/'old-mm.dxf',o/'revision-m.dxf',*common,'--output',o/'diff-change.json','--svg',o/'diff-change.svg',expect=1)
 eq=json.loads((o/'diff-equal.json').read_text());ch=json.loads((o/'diff-change.json').read_text())
 assert eq['counts']['unchanged']==7 and ch['counts']['modified']==1 and abs(ch['modified'][0]['distance']-100)<1e-7
 # 4 and 5: explicit semantic solids, cut plane, two different city heights; never infer missing height.
 p=Path(__file__).with_name('unit.json');c=Path(__file__).with_name('city.json')
 call('plan-to-axonometric','plan_to_axono.py',p,'--out',o/'unit')
 call('city-axonometric-generator','city_axono.py',c,'--out',o/'city')
 unit=json.loads((o/'unit'/'report.json').read_text());city=json.loads((o/'city'/'report.json').read_text())
 assert unit['cut_height_mm']==1600 and [x['height_m']for x in city['buildings']]==[4,12] and all(x['footprint_area_m2']==100 for x in city['buildings'])
 # DXF read-back is a separate check from export, not native CAD UI validation.
 files=[o/'floor.dxf',o/'unit'/'axonometric.dxf',o/'city'/'axonometric.dxf']
 for q in files:assert len(ezdxf.readfile(q).modelspace())>0
 badcity=json.loads(c.read_text());badcity['buildings'][0].pop('height_m')
 bc=dump(o,'missing-city-height.json',badcity)
 call('city-axonometric-generator','city_axono.py',bc,'--out',o/'city-invalid',expect=2)
 report={'status':'independent synthetic CAD suite passed','floor_area_m2':200,'covered_m2':136,'documented_entries':4,'overlap_detected':True,
 'equivalent_dxf_unchanged':7,'revised_jamb_mm':100,'unit_cut_mm':1600,'city_heights_m':[4,12],
 'readback_dxf_count':3,'missing_height_rejected':True,'physical_or_native_ui_validation':False}
 dump(o,'demo-summary.json',report);print(json.dumps(report,indent=2))
if __name__=='__main__':main()
