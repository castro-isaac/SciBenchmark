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
return np.exp(np.outer(lam,(x+1)/2)) @ (w/2)''' for n in (4,6,10)}})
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
        else:
            raise KeyError(key)
