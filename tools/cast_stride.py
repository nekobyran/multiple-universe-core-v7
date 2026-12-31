"""Retarget only the two side steps. Units are metres and the character faces +Z."""
from cast_wardrobe import Skeleton,between,rotate,product,normalize
import numpy as np

# Minimum lateral distance for each pair of boots, including its cuff clearance.
STANCE={'rookie':.181,'phantom':.166,'nightingale':.182,'wind':.172,'web':.189,
        'mouse':.156,'heavy':.336,'firefly':.184,'pilot':.131}
SIDES=('L','R')
INVERSE=np.array([-1.,-1.,-1.,1.])

def skeleton(config,tracks):
    rot={name:value for (name,path),value in tracks.items() if path=='rotation'}
    loc={name:value for (name,path),value in tracks.items() if path=='translation'}
    return Skeleton(config,len(loc['Hips']),rot,loc)

def fit_step(actor,config,tracks,times):
    sk=skeleton(config,tracks)
    old=sk.transforms
    left,right=[old['Foot.'+side][0] for side in SIDES]
    spacing=left[:,0]-right[:,0]
    # Both feet use the same linear transformation. This preserves the constant
    # stance velocity of a planted sole and the original airborne interval.
    gain=.54
    offset=.5*(STANCE[actor]-gain*spacing.min())
    hip_delta=np.zeros_like(old['Hips'][0])
    hip_delta[:,0]=(gain-1.)*old['Hips'][0][:,0]
    goals={}
    speed=[]
    height=[]
    for sign,side in ((1,'L'),(-1,'R')):
        a,b,c=[old[n+'.'+side][0] for n in ('UpperLeg','LowerLeg','Foot')]
        target=c.copy()
        target[:,0]=c[:,0]*gain+sign*offset
        u=np.linalg.norm(b[0]-a[0])
        v=np.linalg.norm(c[0]-b[0])
        dp=target-a-hip_delta
        reach=(u+v)*.9994
        limit=target[:,1]+np.sqrt(reach**2-dp[:,0]**2-dp[:,2]**2)-a[:,1]
        height.append(limit)
        goals[side]=(target,u,v)
        planted=c[:,1]<c[:,1].min()+.001
        speed.extend(np.abs(np.diff(target[:,0])/np.diff(times))[planted[:-1]&planted[1:]])
    maximum=np.minimum(*height)
    # Lower the hips only as far as required to keep the supporting leg reachable.
    # Ease the neighbouring frames without lifting the pelvis beyond reach.
    floor=np.minimum(maximum,0.)
    curve=np.pad(floor[:-1],2,mode='wrap')
    bias=np.convolve(curve,[.08,.24,.36,.24,.08],mode='valid')
    hip_delta[:,1]=np.minimum(maximum,np.r_[bias,bias[0]])
    tracks['Hips','translation']+=hip_delta
    def local(parent,q):
        value=normalize(product(parent*INVERSE,q))
        value[value[:,3]<0]*=-1.
        value[-1]=value[0]
        return value
    for sign,side in ((1,'L'),(-1,'R')):
        upper,knee,foot=['UpperLeg.'+side,'LowerLeg.'+side,'Foot.'+side]
        a,qa=old[upper]
        b,qb=old[knee]
        c,qc=old[foot]
        goal,u,v=goals[side]
        start=a+hip_delta
        axis=normalize(goal-start)
        length=np.linalg.norm(goal-start,axis=1,keepdims=True)
        # Analytic triangle solution with a forward pole in the moving pelvis.
        pole=rotate(old['Hips'][1],np.array([sign*.085,0.,1.]))
        bend=normalize(pole-axis*(axis*pole).sum(1,keepdims=True))
        along=(u*u-v*v+length**2)/(2.*length)
        joint=start+along*axis+np.sqrt(np.maximum(0.,u*u-along**2))*bend
        top=normalize(product(between(b-a,joint-start),qa))
        low=normalize(product(between(c-b,goal-joint),qb))
        tracks[upper,'rotation']=local(old['Hips'][1],top)
        tracks[knee,'rotation']=local(top,low)
        tracks[foot,'rotation']=local(low,qc)
        half=tracks[knee,'rotation'].copy()
        half[:,3]+=1.
        tracks['Flex.Knee.'+side,'rotation']=normalize(half)
    tracks['Hips','translation'][-1]=tracks['Hips','translation'][0]
    actual=skeleton(config,tracks).transforms
    distances=(actual['Foot.L'][0][:,0]-actual['Foot.R'][0][:,0])
    residual=max(np.max(abs(actual['Foot.'+s][0]-goals[s][0])) for s in SIDES)
    if distances.min()<STANCE[actor]-.00001 or residual>.00002:
        raise ValueError((actor,float(distances.min()),float(residual)))
    return dict(minWidthMm=round(float(distances.min()*1000),2),
                oldWidthMm=round(float(spacing.min()*1000),2),
                ankleTargetErrorMm=round(float(residual*1000),5),
                rate=round(float(np.median(speed)),5))
