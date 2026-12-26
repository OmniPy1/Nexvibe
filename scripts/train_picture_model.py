"""Train the small residual network used by NexVibe's GLES video effect.

Run with Python 3 and NumPy. No downloads or user frames. Output goes to stdout.
Each example is a random subpixel view of an antialiased edge, narrow line,
corner or texture. The label is the missing luma at the output pixel. Inputs
are the same bilinear samples and local derivatives as in the fragment shader.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np

rng = np.random.default_rng(928)
def batch(n):
    def sample(a, b):
        return rng.uniform(a, b, (n, 1, 1))
    a = sample(0, np.pi)
    phase = sample(-1.6, 1.6)
    width = sample(.25, 1.6)
    sharp = sample(2, 9)
    freq = sample(.5, 3.2)
    kind = rng.integers(4, size=(n, 1, 1))
    axis = np.arange(-1, 3)
    u, v = sample(0, 1), sample(0, 1)
    ca, sa = np.cos(a), np.sin(a)
    # One high resolution sample for the reference. Four by four source
    # neighborhood spans the 3 x 3 bilinear reads at the requested phase.
    def scene(x,y):
        r = ca*x + sa*y - phase
        t = ca*y - sa*x + width - .8
        z = np.where(kind==0, np.tanh(sharp*r),
            np.where(kind==1, np.tanh(sharp*(width - abs(r))),
            np.where(kind==2, np.tanh(sharp*np.minimum(r,t)), np.sin(freq*r))))
        return z
    x = axis[None,None,:] - u
    y = axis[None,:,None] - v
    scale = sample(-.48, .48)
    target = .5 + scale*scene(0,0)
    # Simulate downsampling plus low-level source noise.
    grid = .5 + scale * sum(scene(x+i,y+j) for i in (-.25,.25) for j in (-.25,.25))*.25
    grid += rng.normal(size=grid.shape) * sample(0,.014)
    ix = grid[:,:,:-1]*(1-u) + grid[:,:,1:]*u
    p = (ix[:,:-1,:]*(1-v) + ix[:,1:,:]*v).reshape(n,9)
    c = p[:,4:5]
    l = p[:, [1,3,0,2]]
    h = p[:, [7,5,8,6]]
    return np.hstack([l+h-2*c,abs(l-h)]), target.reshape(n,1)-c

def train():
    x, y = batch(140000)
    vx, vy = batch(16000)
    # 8 inputs, 12 rectifiers, one residual. Subtract the response at
    # zero input so a uniform frame remains identical for every intensity.
    w = [rng.normal(0,.35,(8,12)),rng.uniform(-.08,.08,(12,)),rng.normal(0,.1,(12,1))]
    m = [0]*3
    v = [0]*3
    for i in range(1,6001):
        ids = rng.integers(len(x),size=512)
        f = x[ids]
        a,b,o = w
        z = f@a + b
        r = np.maximum(z,0)-np.maximum(b,0)
        d = np.clip(r@o-y[ids],-.16,.16)/len(ids)
        g = d@o.T
        u = g*(z>0)
        for k,grad in enumerate([f.T@u, (u-g*(b>0)).sum(0), r.T@d]):
            m[k] = .9*m[k]+.1*grad
            v[k] = .999*v[k]+.001*grad**2
            w[k] -= (.004 if i < 4600 else .0006)*m[k]/(1-.9**i)/(np.sqrt(v[k]/(1-.999**i))+1e-8)
    a,b,o=w
    estimate = (np.maximum(vx@a+b,0)-np.maximum(b,0))@o
    print('// Synthetic validation MAE, bilinear %.6f, network %.6f' % (abs(vy).mean(),abs(vy-estimate).mean()))
    def gl(x):
        return ','.join('%.7f'%q for q in x.flatten())
    print('float residual(vec4 curvature, vec4 gradient) {')
    print('    float value = %.8f;' % float((-np.maximum(b,0)@o).item()))
    for k in range(0,12,4):
        sl = slice(k,k+4)
        print('    value += dot(vec4(%s), max(vec4(0.0),' % gl(o[sl]))
        print('        mat4(%s)*curvature +' % gl(a[:4,sl]))
        print('        mat4(%s)*gradient +' % gl(a[4:,sl]))
        print('        vec4(%s)));' % gl(b[sl]))
    print('    return value;\n}')
if __name__ == '__main__':
    train()
