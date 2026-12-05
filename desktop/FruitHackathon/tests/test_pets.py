from fruit_app.pet import Pet
from fruit_app.pets_catalog import CATALOG
from types import SimpleNamespace

def test_pet_lifecycle(tmp_path):
    p=Pet(tmp_path/'pet.json')
    for kind in CATALOG:
        p.choose(kind,'Друг')
        assert p.data['pet_type_id']==kind
    result=SimpleNamespace(is_demo=True,detections=[SimpleNamespace(class_name='apple')]*20)
    p.collect(result)
    p.data['hunger']=0
    assert p.state=='crying'
    assert p.feed('apple')
    assert p.state!='crying'
    for _ in range(10): p.feed('apple')
    assert p.data['level']==2
    remaining=p.data['inventory']['apple']
    p.choose('dog','Пёс')
    assert p.data['level']==1 and p.data['inventory']['apple']==remaining
    restored=Pet(p.path)
    assert restored.data['pet_type_id']=='dog'
    assert not restored.feed('pear')
    restored.data['last_tick']-=10000
    restored.tick()
    assert restored.state=='crying'
