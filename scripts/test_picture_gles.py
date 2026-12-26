# Offscreen GLES test for Linux with Mesa, Python 3 and NumPy. No Android SDK required.
import ctypes as c, os, re, pathlib, numpy as np
os.environ["EGL_PLATFORM"]="surfaceless"
E=c.CDLL("libEGL.so.1")
G=c.CDLL("libGLESv2.so.2")
I,U,F,P,S=c.c_int,c.c_uint,c.c_float,c.c_void_p,c.c_char_p
def fn(lib,name,r,*a):
    f=getattr(lib,name); f.argtypes=list(a); f.restype=r;return f
def gl(name,r,*a):return fn(G,'gl'+name,r,*a)
def egl(name,r,*a):return fn(E,'egl'+name,r,*a)
def ints(*s):return (I*len(s))(*s)
def vals(*s):return (F*len(s))(*s)
d=egl("GetDisplay",P,P)(None)
assert egl("Initialize",I,P,P,P)(d,None,None)
cfg=P()
n=I()
assert egl("ChooseConfig",I,P,P,P,I,P)(d,ints(0x3033,1,0x3040,4,0x3024,8,0x3023,8,0x3022,8,0x3021,8,0x3038),c.byref(cfg),1,c.byref(n)) and n.value
w,h=96,64
s=egl("CreatePbufferSurface",P,P,P,P)(d,cfg,ints(0x3057,w,0x3056,h,0x3038))
ctx=egl("CreateContext",P,P,P,P,P)(d,cfg,None,ints(0x3098,2,0x3038))
assert egl("MakeCurrent",I,P,P,P,P)(d,s,s,ctx)
print(gl('GetString',S,U)(0x1F02))
src=next((pathlib.Path(__file__).resolve().parents[1] / 'composeApp' / 'src').rglob('PictureShader.kt')).read_text()
program = gl("CreateProgram",U)()
for kind,code in zip([0x8b31,0x8b30],re.findall('= """(.*?)"""',src,re.S),strict=True):
    vertex=gl("CreateShader",U,U)(kind)
    gl("ShaderSource",None,U,I,P,P)(vertex,1,c.byref(S(code.encode())),None)
    gl("CompileShader",None,U)(vertex)
    gl("GetShaderiv",None,U,U,P)(vertex,0x8b81,c.byref(n))
    log=c.create_string_buffer(4096)
    gl("GetShaderInfoLog",None,U,I,P,P)(vertex,4096,None,log)
    assert n.value,log.value
    gl("AttachShader",None,U,U)(program,vertex)
gl("LinkProgram",None,U)(program)
gl("GetProgramiv",None,U,U,P)(program,0x8b82,c.byref(n))
assert n.value
gl("UseProgram",None,U)(program)
def loc(name):
    a=gl("GetUniformLocation",I,U,S)(program,name.encode());assert a>=0;return a
attr=gl("GetAttribLocation",I,U,S)(program,b'position')
coords=vals(-1,-1,0,1,1,-1,0,1,-1,1,0,1,1,1,0,1)
gl("VertexAttribPointer",None,U,I,U,U,I,P)(attr,4,0x1406,0,0,coords)
gl("EnableVertexAttribArray",None,U)(attr)
tex=U()
gl("GenTextures",None,I,P)(1,c.byref(tex))
gl("BindTexture",None,U,U)(3553,tex)
for p,v in [(10241,9729),(10240,9729),(10242,33071),(10243,33071)]:
    gl("TexParameteri",None,U,U,I)(3553,p,v)
gl("Uniform1i",None,I,I)(loc("frame"),0)
def render(img,bypass=0,detail=(.6,.3,.3),tone=(.2,.16,.3)):
    gl("TexImage2D",None,U,I,I,I,I,I,U,U,P)(3553,0,6408,img.shape[1],img.shape[0],0,6408,5121,img.ctypes.data)
    gl("Uniform1f",None,I,F)(loc("original"),bypass)
    gl("Uniform2f",None,I,F,F)(loc("pixel"),1/img.shape[1],1/img.shape[0])
    for key,x in [('detail',detail),('tone',tone)]: gl("Uniform3f",None,I,F,F,F)(loc(key),*x)
    gl("DrawArrays",None,U,I,I)(5,0,4)
    out=np.zeros((h,w,4),dtype=np.uint8)
    gl("ReadPixels",None,I,I,I,I,U,U,P)(0,0,w,h,6408,5121,out.ctypes.data)
    assert gl("GetError",U)()==0
    return out
img=np.random.default_rng(2026).integers(10,245,(h,w,4),dtype=np.uint8)
img[:,:,3]=255
raw=render(img,1)
assert np.array_equal(raw,img)
small=img[::2,::2].copy()
plain=render(small,1)
restored=render(small,detail=(1,0,0),tone=(0,0,0))
assert not np.array_equal(restored,plain)
flat=np.full_like(small,100)
assert np.array_equal(render(flat,tone=(0,0,0)),render(flat,1))
for i in range(6):
    v=[.6,.3,.3,.2,.16,.3]
    v[i]=0
    assert not np.array_equal(render(small),render(small,detail=v[:3],tone=v[3:])),i
print('GLES compile, link, draw, original bypass, 2x reconstruction, flat field and all six adjustments passed')
