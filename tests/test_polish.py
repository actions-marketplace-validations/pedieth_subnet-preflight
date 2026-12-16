import json, os, unittest
from preflight.pages import render_pages_html, render_index_html
from preflight.stress import run_stress

ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(p): return json.load(open(os.path.join(ROOT,p)))
class Polish(unittest.TestCase):
 def test_dashboard(self):
  s=load('examples/scenario-healthy.json'); h=render_pages_html(s,run_stress(s))
  for x in ['Pre-launch testing for Bittensor subnets','github.com/pedieth/subnet-preflight','Use in CI',"rel='icon'","name='description'",'og:image','tabular-nums','read-only, no wallet','MIT','Updated daily','HHI','Gini','concentration','inequality']:
   self.assertIn(x,h)
  self.assertRegex(h,r'Miner \d+ takes [\d.]+%')
 def test_index(self):
  s=load('examples/scenario-healthy.json'); a=dict(s,source={'netuid':1}); b=dict(s,source={'netuid':3}); h=render_index_html([a,b])
  self.assertIn('Subnet',h); self.assertIn('WARN',h.upper())
 def test_repo_files(self):
  self.assertFalse(os.path.exists(os.path.join(ROOT,'PLAN.md')))
  self.assertFalse(os.path.exists(os.path.join(ROOT,'REGISTRATION.md')))
  ci=open(os.path.join(ROOT,'.github/workflows/ci.yml')).read()
  self.assertNotIn('PLAN.md',ci); self.assertNotIn('REGISTRATION.md',ci)
  r=open(os.path.join(ROOT,'README.md')).read()
  for x in ['actions/workflows/ci.yml/badge.svg','actions/workflows/pages.yml/badge.svg','License-MIT','Python-3.10','zero dependencies','dashboard.png','pedieth.github.io/subnet-preflight']:
   self.assertIn(x,r)
  self.assertNotIn('PLAN.md',r)
  a=open(os.path.join(ROOT,'action.yml')).read(); self.assertIn('branding:',a); self.assertIn('icon:',a); self.assertIn('color:',a)
  self.assertTrue(os.path.exists(os.path.join(ROOT,'dashboard.png')))
  self.assertTrue(os.path.exists(os.path.join(ROOT,'social-preview.png')))
if __name__=='__main__': unittest.main()
