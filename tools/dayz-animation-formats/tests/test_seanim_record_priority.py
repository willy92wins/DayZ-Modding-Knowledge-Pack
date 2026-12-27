"""Ordinary SEAnim record parsing must prefer a frame error over scalar errors."""
import struct
import math
import pytest
from dayz_animation_formats.errors import AnimationFormatError
from dayz_animation_formats.seanim import read_seanim_bytes, write_seanim_bytes

@pytest.mark.parametrize("frames,index", [(10,"B"),(256,"H"),(65536,"I")])
@pytest.mark.parametrize("precision,scalar", [("float32","f"),("float64","d")])
def test_frame_error_precedes_nonfinite_in_same_record(frames,index,precision,scalar):
    vectors={"position_keys":[1.25,2.5,-3.75], "rotation_keys":[.125,.25,-.375,.5], "scale_keys":[5.25,6.5,7.75]}
    document={"anim_type":0,"format":"seanim","frame_count":frames,"framerate":30.0,"looped":False,"notes":[],"presence_flags":7,"precision":precision,"version":1,"bones":[{"flags":0,"modifier":None,"name":"decoration",**{name:[{"frame":0,"value":v}] for name,v in vectors.items()}}]}
    data=write_seanim_bytes(document)
    width=struct.calcsize("<"+index)
    scalar_size=struct.calcsize("<"+scalar)
    for vector in vectors.values():
        wire=struct.pack("<"+str(len(vector))+scalar,*vector)
        assert data.count(wire)==1
        start=data.index(wire)
        offset=start-width
        bad=data[:offset]+struct.pack("<"+index,frames)+struct.pack("<"+scalar,math.nan)+data[start+scalar_size:]
        with pytest.raises(AnimationFormatError) as caught:
            read_seanim_bytes(bad)
        assert caught.value.code=="SEANIM_FRAME_INDEX"
        assert caught.value.offset==offset
