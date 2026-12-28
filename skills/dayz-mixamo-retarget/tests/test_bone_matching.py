"""Synthetic text-only animation bone matching regressions; no Blender or assets."""
import importlib.util
from pathlib import Path
import random
import re
from difflib import SequenceMatcher
import pytest


def load_module():
    p = Path(__file__).resolve().parents[1] / 'scripts' / 'bone_matching.py'
    spec = importlib.util.spec_from_file_location('bone_matching_test_module', p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def reference_normalize(name):
    return re.sub(r'_+', '_', re.sub(r'[^a-z0-9.]', '_', name.lower())).strip('_')


def reference_similarity(a, b):
    a, b = reference_normalize(a), reference_normalize(b)
    if a == b:
        return 1.0
    bonus = 0.0
    if a in b or b in a:
        bonus += 0.15
    if any(a.startswith(p) and b.startswith(p) for p in ('left','right','up','low','upper','lower')):
        bonus += 0.1
    if any(a.endswith(p) and b.endswith(p) for p in ('_l','_r','.l','.r')):
        bonus += 0.1
    ad, bd = re.findall(r'\d+', a), re.findall(r'\d+', b)
    if ad and bd and ad == bd:
        bonus += 0.1
    if any(k in a and k in b for k in ('arm','hand','leg','foot','finger','thumb','index','middle','ring','pinky','shoulder','elbow','wrist','hip','knee','ankle','toe','spine','neck','head')):
        bonus += 0.05
    return min(SequenceMatcher(None,a,b).ratio()+bonus,1.0)


def test_normalized_and_exact_score_parity():
    m=load_module()
    names=['','_','...','Left_Arm','left-arm','leftArm01','Spine1','Spine_01','arm.l','arm_r','é','İ','ß','Σ','中','a\tb\nc','x'*210,'x'*209+'y']
    rng=random.Random(9217)
    names.extend(''.join(rng.choices('abAB_-.123 éßİ中',k=rng.randrange(40))) for _ in range(60))
    for x in names:
        assert m.normalize_bone_name(x)==reference_normalize(x)
    for _ in range(500):
        a,b=rng.choice(names),rng.choice(names)
        assert m.calculate_similarity(a,b)==reference_similarity(a,b)

@pytest.mark.parametrize('threshold',[0.,.6,1.,1.1,float('nan')])
def test_find_first_tie_and_threshold(threshold):
    m=load_module();targets=['LeftArm','leftarm','LEFTARM','RightArm']
    expected=('LeftArm',1.0) if threshold<=1. else (None,0.0)
    for t in (targets,tuple(targets),iter(targets)):
        assert m.find_best_match('leftarm',t,threshold,True)==expected


def test_aliases_duplicate_order_and_empty_name():
    m=load_module();source=['a','b','a','_'];targets=['A','a','B','b',''];aliases={'a':['a'],'b':['b']}
    assert list(m.fuzzy_match_bones(source,targets,aliases,threshold=1.).items())==[('a','A'),('b','B')]
    assert m.fuzzy_match_bones(['a'],['a'],threshold=float('nan'))=={}
    assert m.fuzzy_match_bones(['_'],[''],threshold=1.)=={}


def test_prepared_target_reuse_no_stale_state():
    m=load_module();source=['LeftArm','RightArm','Spine1','Spine2'];target=['rightarm','spine2','leftarm','spine1']
    expected=[('LeftArm','leftarm'),('RightArm','rightarm'),('Spine1','spine1'),('Spine2','spine2')]
    assert list(m.fuzzy_match_bones(source,target).items())==expected
    assert list(m.fuzzy_match_bones(list(reversed(source)),target).items())==list(reversed(expected))
    assert list(m.fuzzy_match_bones(source,target).items())==expected


def test_side_effect_threshold_preserves_fresh_target_lists():
    m=load_module();targets=['ax','zz']
    class MutatingThreshold:
        def __init__(self):self.calls=0
        def __le__(self,score):
            self.calls+=1
            if self.calls==1:targets.append('cd')
            return True
    t=MutatingThreshold()
    assert list(m.fuzzy_match_bones(['ab','cd'],targets,threshold=t).items())==[('ab','ax'),('cd','cd')]
    assert targets==['ax','zz','cd'] and t.calls==2


def test_custom_matcher_and_public_scorer_fallback(monkeypatch):
    m=load_module();calls=[]
    class RatioOnly:
        def __init__(self,unused,a,b):calls.append((a,b));self.a=a;self.b=b
        def ratio(self):return .5
    monkeypatch.setattr(m,'SequenceMatcher',RatioOnly)
    assert m.fuzzy_match_bones(['x','y'],['a','b'],threshold=.1)=={'x':'a','y':'b'}
    assert calls==[('x','a'),('x','b'),('y','b')]
    monkeypatch.setattr(m,'calculate_similarity',lambda a,b:1.)
    assert m.fuzzy_match_bones(['x'],['b','a'],threshold=.1)=={'x':'b'}


def test_str_subclass_and_empty_unsupported_source():
    m=load_module()
    class Odd(str):
        def lower(self):return 'special'
    assert m.find_best_match(Odd('x'),['no','special'],threshold=1.)=='special'
    assert m.find_best_match(None,[],return_score=True)==(None,0.)
