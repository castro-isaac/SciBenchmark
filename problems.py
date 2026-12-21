"""Suite v1. All inputs and outputs are real double precision."""
import numpy as np

PROBLEMS = {
    'heat': dict(title='Periodic heat equation', area='PDEs',
        equation='uₜ = ν uₓₓ', args='u, nu, T',
        description='Return the solution at T on the same 512 equispaced points in [0, 2π). Initial data are periodic Fourier sums through mode 12. Diffusivity ν and time T are positive.',
        methods={
            'Fourier propagation': '''k = np.fft.rfftfreq(u.size, 1/u.size)
return np.fft.irfft(np.fft.rfft(u)*np.exp(-nu*T*k**2))''',
            'Centered differences': '''k = np.arange(u.size//2+1)
h = 2*np.pi/u.size
return np.fft.irfft(np.fft.rfft(u)*np.exp(-4*nu*T*(np.sin(k*h/2)/h)**2))''',
            'Fourth-order stencil': '''k = np.arange(u.size//2+1)
h = 2*np.pi/u.size
s = np.sin(k*h/2)**2
return np.fft.irfft(np.fft.rfft(u)*np.exp(-4*nu*T*s*(1+s/3)/h**2))''',
            'Dense Fourier sum': '''k = np.arange(-12,13)
V = np.exp(2j*np.pi*np.outer(np.arange(u.size)/u.size,k))
return (V @ ((V.conj().T @ u)*np.exp(-nu*T*k*k))).real/u.size'''}),
    'spd': dict(title='Positive definite systems', area='Linear algebra',
        equation='Ax = b', args='A, b',
        description='Solve a dense 96 × 96 symmetric positive definite system. Return a vector of length 96. The spectrum lies in [1, 10].',
        methods={'Direct solve':'return np.linalg.solve(A,b)',
                 'Cholesky':'''L = np.linalg.cholesky(A)
return np.linalg.solve(L.T, np.linalg.solve(L,b))''',
                 'Richardson':'''x = np.zeros_like(b)
for _ in range(50):
    x += (2/11)*(b-A@x)
return x'''}),
    'ode': dict(title='Harmonic oscillator', area='ODEs',
        equation='q″ + ω²q = 0', args='state, omega, T',
        description='Advance [position, velocity] from time zero to T. Return both components. Frequency ω ranges from 1 to 4 and T ranges from 1 to 3.',
        methods={'Exact rotation':'''c, s = np.cos(omega*T), np.sin(omega*T)
q, v = state
return [c*q+s*v/omega, c*v-s*omega*q]''',
                 **{f'Verlet · {n} steps':f'''q, v = state
h = T/{n}
for _ in range({n}):
    v -= h*omega**2*q/2
    q += h*v
    v -= h*omega**2*q/2
return [q,v]''' for n in (128,512,2048)}}),
    'box': dict(title='Box-constrained quadratic', area='Optimization',
        equation='min ½ Σ aᵢxᵢ² − bᵀx', args='a, b',
        description='Find the minimizer over 0 ≤ xᵢ ≤ 1 for 2,048 variables. The diagonal weights aᵢ lie in [1, 5]. Return the minimizer as a vector.',
        methods={'Projection':'return np.clip(b/a,0,1)',
                 **{f'Projected gradient · {n}':f'''x = np.zeros_like(b)
for _ in range({n}):
    x = np.clip(x-(a*x-b)/3,0,1)
return x''' for n in (12,24,48)}}),
    'quad': dict(title='Exponential integrals', area='Quadrature',
        equation='∫₀¹ exp(λx) dx', args='lam',
        description='Evaluate the integral for each of 256 parameters λ in [−5, 5]. Return a vector in input order. The limiting value at zero is 1.',
        methods={'Stable formula':'''return np.divide(np.expm1(lam),lam,out=np.ones_like(lam),where=lam!=0)''',
                 **{f'Gauss–Legendre · {n}':f'''x,w = np.polynomial.legendre.leggauss({n})
return np.exp(np.outer(lam,(x+1)/2)) @ (w/2)''' for n in (4,6,10)}}),
    'poisson': dict(title='2D periodic Poisson', area='PDEs',
        equation='−Δu = f', args='f',
        description='Solve on [0, 2π)² using 32 equally spaced points per axis. The 32 × 32 forcing has zero mean and frequencies up to 4 per axis. Return the zero-mean solution flattened in row-major order (1,024 values).',
        methods={name: '''n = len(f)
k = np.fft.fftfreq(n, 1/n)
h = 2*np.pi/n
d = '''+symbol+'''
den = d[:,None]+d
den[0,0] = 1
u = np.fft.fft2(f)/den
u[0,0] = 0
return np.fft.ifft2(u).real.ravel()''' for name,symbol in [
            ('Spectral inversion','k*k'),
            ('Five-point stencil','4*np.sin(k*h/2)**2/h**2'),
            ('Fourth-order stencil','4*np.sin(k*h/2)**2*(1+np.sin(k*h/2)**2/3)/h**2')]}),
    'least': dict(title='Overdetermined least squares', area='Linear algebra',
        equation='min ‖Ax − b‖₂', args='A, b',
        description='Find the 32 least-squares coefficients for a dense 160 × 32 matrix with singular values from 1 to 1,000. The right-hand side includes a nonzero residual. Accuracy is measured against the minimizer.',
        methods={'Reduced QR':'''Q,R = np.linalg.qr(A)
return np.linalg.solve(R,Q.T@b)''',
                 'SVD least squares':'return np.linalg.lstsq(A,b,rcond=None)[0]',
                 'Normal equations':'return np.linalg.solve(A.T@A,A.T@b)'}),
    'pendulum': dict(title='Nonlinear pendulum', area='ODEs',
        equation='θ″ + sin θ = 0', args='state, T',
        description='Advance [angle in radians, angular velocity] to T ∈ [2, 6]. Initial angles lie in [0.5, 2.5] and velocities in [−0.5, 0.5]. Return both components without wrapping the angle.',
        methods={f'RK4 · {n} steps':f'''q,v = state
h = T/{n}
for _ in range({n}):
    a = -np.sin(q)
    v2 = v+h*a/2
    b = -np.sin(q+h*v/2)
    v3 = v+h*b/2
    c = -np.sin(q+h*v2/2)
    v4 = v+h*c
    d = -np.sin(q+h*v3)
    q += h*(v+2*v2+2*v3+v4)/6
    v += h*(a+2*b+2*c+d)/6
return [q,v]''' for n in (4096,64,16)}),
    'simplex': dict(title='Simplex projection', area='Optimization',
        equation='min ‖x − y‖₂  ·  x ≥ 0, Σxᵢ = 1', args='y',
        description='Project 2,048 independent standard normal samples onto the probability simplex. Return the nearest nonnegative vector whose entries sum to one. Scoring uses relative distance to the projection.',
        methods={'Sorted threshold':'''z = np.sort(y)[::-1]
t = (np.cumsum(z)-1)/np.arange(1,y.size+1)
return np.maximum(y-t[z>t][-1],0)''',
                 **{f'Bisection · {n} steps':f'''hi = y.max()
lo = hi-1
for _ in range({n}):
    mid = (lo+hi)/2
    if np.maximum(y-mid,0).sum()>1:
        lo = mid
    else:
        hi = mid
return np.maximum(y-(lo+hi)/2,0)''' for n in (12,48)}}),
    'oscillatory': dict(title='Oscillatory integrals', area='Quadrature',
        equation='∫₀¹ cos(ωx) dx', args='omega',
        description='Integrate for 256 frequencies in [0, 80], including zero and multiples of π. Return a vector in input order. The limiting value at zero is one.',
        methods={'Normalized sinc':'return np.sinc(omega/np.pi)',
                 **{f'Composite midpoint · {n}':f'''x = (np.arange({n})+0.5)/{n}
return np.cos(np.outer(omega,x)).mean(axis=1)''' for n in (64,256)}}),
    'advection': dict(title='Periodic advection',area='PDEs',args='u, c, T',
        equation='uₜ + c uₓ = 0',
        description='Translate a periodic signal on 512 uniform samples of [0, 2π) to time T in [0.1, 2]. The initial signal uses modes 1 through 12. Speed c lies in [−2, 2]. Return 512 samples on the original grid.',
        methods={'Fourier shift':'''k = np.arange(u.size//2+1)
return np.fft.irfft(np.fft.rfft(u)*np.exp(-1j*k*c*T))''',
                 'Linear interpolation':'''x = np.arange(u.size)
return np.interp(x-c*T*u.size/(2*np.pi),x,u,period=u.size)'''}),
    'eigen': dict(title='Symmetric eigenvalues',area='Linear algebra',args='A',
        equation='Av = λv',
        description='Return all 64 eigenvalues of a real symmetric 64 × 64 matrix in ascending order. The eigenvalues lie in [−8, 8]. Return a flat vector without eigenvectors.',
        methods={'Symmetric solver':'return np.linalg.eigvalsh(A)',
                 'Full decomposition':'return np.linalg.eigh(A)[0]'}),
    'logistic': dict(title='Logistic growth',area='ODEs',args='y, r, K, T',
        equation='y′ = ry(1 − y/K)',
        description='Advance 256 independent populations with initial values y in [0.1, 1], rates r in [0.2, 2] and carrying capacities K in [2, 5] to the common time T in [1, 3]. Return 256 final values in input order.',
        methods={'Closed form':'return K/(1+(K/y-1)*np.exp(-r*T))',
                 'Midpoint · 128 steps':'''h = T/128
for _ in range(128):
    z = y+h*r*y*(1-y/K)/2
    y = y+h*r*z*(1-z/K)
return y'''}),
    'lasso': dict(title='Sparse shrinkage',area='Optimization',args='y, lam',
        equation='min ½‖x − y‖₂² + λ‖x‖₁',
        description='Return the unconstrained minimizer for a 1,024-element vector y of standard normal samples and a scalar penalty λ in [0.1, 1].',
        methods={'Soft threshold':'return np.sign(y)*np.maximum(np.abs(y)-lam,0)',
                 'Clipped residual':'return y-np.clip(y,-lam,lam)'}),
    'rational': dict(title='Rational integrals',area='Quadrature',args='a',
        equation='∫₀¹ 1/(1 + ax²) dx',
        description='Compute one integral per parameter for 256 nonnegative parameters a in [0, 10], including zero. Return a flat vector in input order.',
        methods={'Arctangent formula':'''s = np.sqrt(a)
return np.divide(np.arctan(s),s,out=np.ones_like(s),where=s>0)''',
                 'Gauss–Legendre · 16':'''x,w = np.polynomial.legendre.leggauss(16)
return (1/(1+np.outer(a,((x+1)/2)**2))) @ (w/2)'''})
}


def source(problem, body):
    return 'import numpy as np\n\ndef solve('+problem['args']+'):\n    '+body.replace('\n','\n    ')+'\n'


def cases(key, seed=418):
    rng = np.random.default_rng(seed)
    for _ in range(5):
        if key == 'heat':
            x = np.arange(512)*2*np.pi/512
            k = np.arange(1,13)
            waves = rng.normal(size=12)*np.sin(np.outer(x,k)+rng.uniform(0,6,12))
            nu, t = rng.uniform(.01,.1), rng.uniform(.1,1)
            yield [waves.sum(1),nu,t], waves @ np.exp(-nu*t*k*k)
        elif key == 'spd':
            q,_ = np.linalg.qr(rng.normal(size=(96,96)))
            A = (q*np.linspace(1,10,96)) @ q.T
            x = rng.normal(size=96)
            yield [A,A@x], x
        elif key == 'ode':
            state = rng.normal(size=2)
            w,t = rng.uniform(1,4),rng.uniform(1,3)
            z = complex(state[0],state[1]/w)*np.exp(-1j*w*t)
            yield [state,w,t], np.array([z.real,w*z.imag])
        elif key == 'box':
            a,b = rng.uniform(1,5,2048),rng.normal(size=2048)*3
            yield [a,b], np.minimum(1,np.maximum(0,b/a))
        elif key == 'quad':
            lam = rng.uniform(-5,5,256)
            lam[0] = 0
            ref = np.ones_like(lam)
            ref[1:] = np.expm1(lam[1:])/lam[1:]
            yield [lam],ref
        elif key == 'poisson':
            x = np.arange(32)*2*np.pi/32
            f = np.zeros((32,32))
            u = np.zeros_like(f)
            for i in range(5):
                for j in range(-4,5):
                    if i == 0 and j <= 0:
                        continue
                    wave = rng.normal()*np.cos(i*x[:,None]+j*x+rng.uniform(0,2*np.pi))
                    u += wave
                    f += (i*i+j*j)*wave
            yield [f],u.ravel()
        elif key == 'least':
            Q,_ = np.linalg.qr(rng.normal(size=(160,33)))
            V,_ = np.linalg.qr(rng.normal(size=(32,32)))
            A = (Q[:,:32]*np.geomspace(1,1000,32)) @ V.T
            x = rng.normal(size=32)
            yield [A,A@x+Q[:,32]],x
        elif key == 'pendulum':
            state = rng.uniform([.5,-.5],[2.5,.5])
            T = rng.uniform(2,6)
            # High-order Taylor integration via the coupled sin/cos equations.
            q,v = state
            h = T/64
            for step in range(64):
                a,b = [q],[v]
                sn,cs = [np.sin(q)],[np.cos(q)]
                for n in range(16):
                    a.append(b[n]/(n+1))
                    b.append(-sn[n]/(n+1))
                    sn.append(np.dot(cs,b[n::-1])/(n+1))
                    cs.append(-np.dot(sn[:n+1],b[n::-1])/(n+1))
                q,v = np.polynomial.polynomial.polyval(h,np.array([a,b]).T)
            yield [state,T],np.array([q,v])
        elif key == 'simplex':
            y = rng.normal(size=2048)
            active = np.ones(y.size,dtype=bool)
            while True:
                t = (y[active].sum()-1)/active.sum()
                if (y[active]>t).all():
                    break
                active = y>t
            yield [y],np.maximum(y-t,0)
        elif key == 'oscillatory':
            w = rng.uniform(0,80,256)
            w[:4] = np.pi*np.array([0,1,10,25])
            ref = np.ones_like(w)
            ref[1:] = np.sin(w[1:])/w[1:]
            ref[1:4] = 0
            yield [w],ref
        elif key == 'advection':
            c,T = rng.uniform(-2,2),rng.uniform(.1,2)
            k = np.arange(1,13)
            amp,phase = rng.normal(size=12),rng.uniform(0,2*np.pi,12)
            x = np.arange(512)*2*np.pi/512
            def signal(t):
                return np.sin(np.outer(x-c*t,k)+phase) @ amp
            yield [signal(0),c,T],signal(T)
        elif key == 'eigen':
            q,_ = np.linalg.qr(rng.normal(size=(64,64)))
            spectrum = np.sort(rng.uniform(-8,8,64))
            A = (q*spectrum) @ q.T
            yield [(A+A.T)/2],spectrum
        elif key == 'logistic':
            y,r,K = rng.uniform(.1,1,256),rng.uniform(.2,2,256),rng.uniform(2,5,256)
            T = rng.uniform(1,3)
            z = y*np.exp(r*T)
            yield [y,r,K,T], K*z/(K-y+z)
        elif key == 'lasso':
            y,lam = rng.normal(size=1024),rng.uniform(.1,1)
            yield [y,lam],np.where(y>lam,y-lam,np.where(y<-lam,y+lam,0))
        elif key == 'rational':
            a = rng.uniform(0,10,256)
            a[0] = 0
            x,w = np.polynomial.legendre.leggauss(64)
            yield [a],(1/(1+np.outer(a,((x+1)/2)**2))) @ (w/2)
        else:
            raise KeyError(key)
