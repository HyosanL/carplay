"""Reproducible offline yaw experiments. No vehicle, phone or firmware writes.

Candidate: steering-word -> steady planar bicycle plus optional understeer/lag.
Independent synthetic reference: two-state lateral dynamics + bounded tire
forces, integrated with RK4. Below 3 m/s and reversing it uses a parking
kinematic reference (explicitly NOT independent validation of that equation).
All steering conversion/tire/mass/inertia values here are assumptions, not F20
identification. The geometry source does not calibrate the installed CAN box.
"""
from dataclasses import asdict,dataclass,replace
from pathlib import Path
import hashlib
import json
import math
import platform
from importlib.metadata import version
import random
import numpy as np
from mods.steering_yaw_model import Parameters,Filter,Observation,Evidence,GuardedYaw,input_reasons,target_yaw

G=9.80665
SOURCES={
    'geometry':'https://www.press.bmwgroup.com/south-africa/article/attachment/T0260230EN/359748',
    'kinematics':'https://www.mathworks.com/help/robotics/ug/mobile-robot-kinematics-equations.html',
    'dynamic_reference':'https://www.mathworks.com/help/vdynblks/ref/bicyclemodel.html'}
BUDGETS=dict(rate_p95_deg_s=.25,heading_max_deg=3.0,path_max_m=5.0,input_valid_fraction=.9)


@dataclass(frozen=True)
class Reference:
    mass: float=1450.0
    inertia: float=2300.0
    front_m: float=1.10
    rear_m: float=1.59
    front_stiffness: float=80000.0
    rear_stiffness: float=90000.0
    friction: float=.9
    ratio: float=15.0
    variable_ratio: float=0.0
    word_zero: float=536.0
    degrees_per_word: float=1.05
    left_sign: int=1
    side_force_n: float=0.0

    @property
    def length(self):return self.front_m+self.rear_m
    @property
    def understeer(self):return self.mass/self.length*(self.rear_m/self.front_stiffness-self.front_m/self.rear_stiffness)


@dataclass(frozen=True)
class Scenario:
    key: str
    label: str
    kmh: float
    duration: float
    amplitude: float
    motion: str='turn'
    gear: str='D'
    angle_policy: str='periodic'
    speed_delay: float=.04
    angle_delay: float=.08
    speed_hz: float=10
    angle_hz: float=5

    def wheel(self,t):
        if self.motion=='straight':return 0.0
        if self.motion=='slalom':return self.amplitude*math.sin(2*math.pi*.35*max(0,t-3)) if t>=3 else 0.0
        if self.motion=='tunnel':return self.amplitude*math.sin(2*math.pi*max(0,t-3)/40) if t>=3 else 0.0
        # Smooth entry, steady wheel, smooth exit. Not the same input as yaw.
        start=3.0;end=max(start+1,min(self.duration-4,16.0))
        if t<start or t>end+1:return 0.0
        if t<start+1:return self.amplitude*.5*(1-math.cos(math.pi*(t-start)))
        if t>end:return self.amplitude*.5*(1+math.cos(math.pi*(t-end)))
        return self.amplitude


def presets():
    return [Scenario('park','정차 중 핸들 회전',0,20,180,gear='P'),
        Scenario('straight40','직진 40 km/h',40,30,0,motion='straight'),
        Scenario('left20','저속 좌회전 20 km/h',20,25,55),
        Scenario('right20','저속 우회전 20 km/h',20,25,-55),
        Scenario('round30','완만한 회전 30 km/h',30,30,40),
        Scenario('slalom50','좌우 전환 50 km/h',50,30,15,motion='slalom'),
        Scenario('tunnel80','터널 완만한 커브 80 km/h',80,60,4,motion='tunnel'),
        Scenario('tunnel110','터널 완만한 커브 110 km/h',110,60,3,motion='tunnel'),
        Scenario('subword','조향값 한 단계 미만 커브 90 km/h',90,30,.45),
        Scenario('reverse5','후진 5 km/h',5,25,70,gear='R'),
        Scenario('changed_only','변화 때만 오는 조향값',30,30,40,angle_policy='changes-only'),
        Scenario('latency','조향 신호 지연 250 ms',50,30,15,motion='slalom',angle_delay=.25),
        Scenario('wet','타이어/노면 변화',60,30,18)]


def profiles():
    p=Parameters(536,1.05,1,15,2.69,Reference().understeer,.10)
    return dict(naive_540=replace(p,word_zero=540,wheel_degrees_per_word=1.0,understeer_s2_per_m=0,lag_s=0),
        calibrated_kinematic=replace(p,understeer_s2_per_m=0,lag_s=0),
        calibrated_dynamic=p,dynamic_deadband1=replace(p,deadband_words=1))


def derivatives(ref,speed,delta,state):
    """Lateral velocity/yaw state. No use of candidate target_yaw here."""
    lateral,yaw=state;lf,lr=ref.front_m,ref.rear_m
    front_slip=delta-math.atan2(lateral+lf*yaw,speed)
    rear_slip=-math.atan2(lateral-lr*yaw,speed)
    front_cap=ref.friction*ref.mass*G*lr/ref.length
    rear_cap=ref.friction*ref.mass*G*lf/ref.length
    front=front_cap*math.tanh(ref.front_stiffness*front_slip/front_cap)
    rear=rear_cap*math.tanh(ref.rear_stiffness*rear_slip/rear_cap)
    return ((front*math.cos(delta)+rear+ref.side_force_n)/ref.mass-speed*yaw,
            (lf*front*math.cos(delta)-lr*rear)/ref.inertia)


def rk4(ref,speed,delta,state,dt):
    k1=derivatives(ref,speed,delta,state)
    k2=derivatives(ref,speed,delta,tuple(state[i]+dt*k1[i]/2 for i in (0,1)))
    k3=derivatives(ref,speed,delta,tuple(state[i]+dt*k2[i]/2 for i in (0,1)))
    k4=derivatives(ref,speed,delta,tuple(state[i]+dt*k3[i] for i in (0,1)))
    return tuple(state[i]+dt*(k1[i]+2*k2[i]+2*k3[i]+k4[i])/6 for i in (0,1))


def reference_trace(scenario,ref,dt):
    times=np.arange(0,scenario.duration+dt/2,dt);rate=[];state=(0.,0.)
    u=scenario.kmh/3.6
    for index,t in enumerate(times):
        wheel=scenario.wheel(float(t) if u<3 or scenario.gear=='R' else max(0,float(t)-dt/2))
        ratio=ref.ratio*(1-ref.variable_ratio*min(abs(wheel)/180,1))
        delta=math.radians(wheel/ratio)
        if u<3 or scenario.gear=='R':
            rate.append((0 if scenario.gear=='P' else -1 if scenario.gear=='R' else 1)*u/ref.length*math.tan(delta))
            continue
        if index==0:rate.append(0.0);continue
        # Small substeps keep the independent dynamic solver numerically stable.
        subdivisions=max(1,math.ceil(dt/.01));step=dt/subdivisions
        for _ in range(subdivisions):state=rk4(ref,u,delta,state,step)
        rate.append(state[1])
    return times,np.asarray(rate)


def pose_proxy(rate,speed,dt):
    """Integrate yaw with known longitudinal speed, isolating yaw-only error.

    No map-matching, initial-position, GNSS, CarPlay fusion, or sideslip estimate.
    This is NOT a prediction of the iPhone's navigation-position error.
    """
    heading=np.cumsum(rate)*dt;mid=heading-rate*dt/2
    x=np.cumsum(np.cos(mid))*speed*dt;y=np.cumsum(np.sin(mid))*speed*dt
    return heading,x,y


def metrics(candidate,reference,kmh,dt,quality):
    h,x,y=pose_proxy(candidate,kmh/3.6,dt);rh,rx,ry=pose_proxy(reference,kmh/3.6,dt)
    return dict(rate_p95_deg_s=float(np.percentile(np.abs(np.degrees(candidate-reference)),95)),
        heading_max_deg=float(np.max(np.abs(np.degrees(h-rh)))),
        path_max_m=float(np.max(np.hypot(x-rx,y-ry))),input_valid_fraction=float(np.mean(quality)))


def meets_budgets(m):
    return all(m[k]<=BUDGETS[k] for k in ('rate_p95_deg_s','heading_max_deg','path_max_m')) and m['input_valid_fraction']>=BUDGETS['input_valid_fraction']


def simulate(scenario,ref=Reference(),dt=.02,models=None):
    models=profiles() if models is None else models
    times,reference=reference_trace(scenario,ref,dt)
    outputs={key:[] for key in models};filters={key:Filter(p) for key,p in models.items()}
    quality=[];last_word=None;angle_ms=None;words=[]
    for t in times:
        if t+1e-8<max(scenario.speed_delay,scenario.angle_delay):
            for key in outputs:outputs[key].append(0.)
            quality.append(False);words.append(None);continue
        # Each sensor is sampled independently, then delivered after its delay.
        sa=math.floor(max(0,float(t)-scenario.angle_delay)*scenario.angle_hz+1e-8)/scenario.angle_hz
        ss=math.floor(max(0,float(t)-scenario.speed_delay)*scenario.speed_hz+1e-8)/scenario.speed_hz
        word=round(ref.word_zero+ref.left_sign*scenario.wheel(sa)/ref.degrees_per_word)
        word=max(1,min(1079,word))
        if scenario.angle_policy=='periodic' or word!=last_word:
            angle_ms=round((sa+scenario.angle_delay)*1000)
        last_word=word;words.append(word)
        o=Observation(round(float(t)*1000),round((ss+scenario.speed_delay)*1000),angle_ms,
                      word,round(scenario.kmh),scenario.gear,1,True)
        quality.append(not input_reasons(o,1))
        for key,model in filters.items():outputs[key].append(model.step(o.ms,o.word,o.kmh,o.gear))
    result={key:{**metrics(np.asarray(values),reference,scenario.kmh,dt,quality)} for key,values in outputs.items()}
    for value in result.values():value['within_simulation_budgets']=meets_budgets(value)
    return dict(scenario=asdict(scenario),reference_model='parking kinematic (not independent)' if scenario.kmh/3.6<3 or scenario.gear=='R' else 'nonlinear-tire 2-state dynamics RK4',
        models=result),dict(time=times,reference=reference,outputs=outputs,words=words,quality=quality)


def bias_sweep():
    cells=[];p=profiles()['calibrated_dynamic'];duration=30.
    for kmh in (20,40,80,90,110):
        for bias in (-4,-1,-.5,-.25,0,.25,.5,1,4):
            # Residual zero error: actual car is exactly straight. The word is
            # constant. A low-pass filter cannot remove this constant bias.
            rate=target_yaw(replace(p,word_zero=540+bias),540,kmh,'D');u=kmh/3.6
            x=u*duration if abs(rate)<1e-12 else u/rate*math.sin(rate*duration)
            y=0 if abs(rate)<1e-12 else u/rate*(1-math.cos(rate*duration))
            cells.append(dict(kmh=kmh,residual_zero_words=bias,seconds=duration,
                yaw_deg_s=math.degrees(rate),heading_drift_deg=abs(math.degrees(rate*duration)),
                yaw_only_path_error_m=math.hypot(x-u*duration,y)))
    return cells


def stress_campaign(trials=48,seed=413):
    """Design stress samples, NOT probabilities/confidence of real F20 errors."""
    rng=random.Random(seed);results=[]
    candidate={'calibrated_dynamic':profiles()['calibrated_dynamic']}
    for trial in range(trials):
        kmh=(40,90)[trial%2]
        ref=Reference(word_zero=536+rng.uniform(-.5,.5),degrees_per_word=1.05*rng.uniform(.95,1.05),
            ratio=15*rng.uniform(.9,1.1),front_stiffness=80000*rng.uniform(.8,1.2),
            rear_stiffness=90000*rng.uniform(.8,1.2),friction=rng.uniform(.6,1),variable_ratio=rng.uniform(0,.15))
        case=Scenario('stress','교정 오차·타이어 가정 변화',kmh,30,3 if kmh==90 else 8,
            motion='tunnel',angle_delay=rng.uniform(.02,.25))
        run,_=simulate(case,ref,dt=.04,models=candidate);m=run['models']['calibrated_dynamic']
        results.append(dict(trial=trial,kmh=kmh,reference_assumptions=asdict(ref),metrics=m))
    return dict(seed=seed,trials=trials,interpretation='bounded design stress samples; not a statistical estimate for this vehicle',
        passed=sum(r['metrics']['within_simulation_budgets'] for r in results),
        heading_error_p95_deg=float(np.percentile([r['metrics']['heading_max_deg'] for r in results],95)),
        path_error_p95_m=float(np.percentile([r['metrics']['path_max_m'] for r in results],95)),results=results)


def log_aggregate(path):
    if path is None:return dict(available=False,vehicle_reference_yaw_available=False)
    from tools.can_web_crosscheck import angle_log_observations
    r=angle_log_observations(Path(path).read_text(encoding='utf8',errors='replace'))
    return dict(available=True,angle_words=r,vehicle_reference_yaw_available=False,
        calibration_pairs_available=False,rate_rmse_computable=False,
        note='Count-only local replay. Unlabelled words cannot validate physical angle/yaw. No raw payload or identifiers exported.')


def fault_suite():
    # This all-true evidence is an isolated TEST FIXTURE so faults reach the
    # numerical guard. It is never loaded into the app or reported as real proof.
    proof=Evidence('vehicle',True,True,True,True,True,True,True)
    base=Observation(1000,960,950,540,36,'D',1,True);p=profiles()['calibrated_dynamic']
    changes=dict(unknown_gear=dict(gear='?'),unconfirmed_N=dict(gear='N'),moving_P=dict(gear='P'),
        invalid_speed=dict(kmh=float('nan')),negative_speed=dict(kmh=-1),speed_overflow=dict(kmh=256),
        stale_speed=dict(speed_ms=100),stale_angle=dict(angle_ms=100),future_angle=dict(angle_ms=1001),
        source_skew=dict(angle_ms=500),old_session=dict(generation=0),
        unvalidated_frame=dict(validated_channel5_frames=False),angle_zero=dict(word=0),
        angle_endpoint=dict(word=1080),angle_overflow=dict(word=65535),
        speed_envelope=dict(kmh=125),lateral_envelope=dict(word=800,kmh=110))
    results=[]
    for name,delta in changes.items():
        result=GuardedYaw(p,proof,1).evaluate(replace(base,**delta))
        results.append(dict(name=name,blocked=result['yaw_rad_s'] is None,reasons=result['reasons'],sent=result['sent']))
    current=GuardedYaw(p,Evidence(),1).evaluate(base)
    results.append(dict(name='current_unverified_vehicle',blocked=current['yaw_rad_s'] is None,reasons=current['reasons'],sent=current['sent']))
    return dict(scope='synthetic fault fixture; not vehicle calibration',total=len(results),
        blocked=sum(r['blocked'] for r in results),results=results)


def decision(nominal,campaign,evidence=Evidence()):
    candidate='calibrated_dynamic';failures=[r['scenario']['key'] for r in nominal if not r['models'][candidate]['within_simulation_budgets']]
    reasons=evidence.missing()
    if failures:reasons.append('simulation_budget_failures')
    if campaign['passed']!=campaign['trials']:reasons.append('parameter_stress_failures')
    # A numerical pass never sets vehicle proof. There is no deployment/flash API.
    return dict(usable_for_current_live_carplay=not reasons,apply_to_firmware=not reasons,
        reasons=reasons,failed_nominal_cases=failures,existing_speed_transport_changed=False,
        gyro_advertised=False,packets_sent=0,hardware_flashed=False)


def create_report(output,*,trials=48,local_rx=None):
    output=Path(output)
    if output.exists():raise FileExistsError('Use a fresh output folder')
    output.mkdir(parents=True)
    nominal=[];traces={}
    for case in presets():
        ref=Reference(friction=.35,front_stiffness=45000,rear_stiffness=65000) if case.key=='wet' else Reference()
        r,trace=simulate(case,ref);nominal.append(r);traces[case.key]=trace
    campaign=stress_campaign(trials);bias=bias_sweep();evidence=Evidence()
    result=dict(version=1,scope='synthetic offline yaw model; NOT vehicle or phone validation',
        assumed_reference=asdict(Reference()),assumed_profiles={k:asdict(v) for k,v in profiles().items()},
        parameter_provenance=dict(wheelbase='BMW 1 Series published 2.690 m; this car not measured',
            nominal_ratio='published 2016 120i/125i 15.0; exact trim/options and variable steering unknown',
            word_zero_and_scale='simulation assumptions, not calibrated',
            mass_inertia_tire_friction_and_lag='simulation assumptions, not identified F20 dynamics',
            candidate_understeer='derived from synthetic nominal reference parameters; optimistic knowledge, stress trials vary the reference'),
        sources=SOURCES,environment=dict(python=platform.python_version(),numpy=version('numpy'),matplotlib=version('matplotlib')),
        budgets=BUDGETS,budget_provenance='engineering experiment budgets, not Apple requirements',
        nominal=nominal,zero_bias_sensitivity=bias,stress=campaign,faults=fault_suite(),
        actual_log=log_aggregate(local_rx),current_evidence=asdict(evidence),decision=decision(nominal,campaign,evidence),
        limits=['reference dynamics and tire parameters are synthetic',
            'parking/reverse use shared kinematic assumptions, not independent validation',
            'pose errors are yaw-only integration proxies; not CarPlay map/fusion predictions',
            'all candidate numeric predictions hold last data; input_valid_fraction separately flags freshness',
            'no unmeasured X/Y gyro axes, GNSS, heading, slip-state or iPhone behavior fabricated'],
        source_sha256={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in ('mods/steering_yaw_model.py','sim/steering_yaw.py')})
    (output/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    plot(output/'simulation.png',result,traces)
    print(json.dumps(dict(output=str(output.resolve()),decision=result['decision'],stress={k:v for k,v in campaign.items() if k!='results'}),ensure_ascii=True,indent=2))
    return result


def plot(path,result,traces):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties
    font=FontProperties(fname='C:/Windows/Fonts/malgun.ttf')
    plt.rcParams.update({'font.family':font.get_name(),'axes.unicode_minus':False,'font.size':10})
    fig,axes=plt.subplots(2,2,figsize=(16,10),layout='constrained')
    trace=traces['tunnel80'];ax=axes[0,0]
    ax.plot(trace['time'],np.degrees(trace['reference']),color='black',label='별도 동역학 기준')
    for name,label in [('calibrated_kinematic','기하학 모델'),('calibrated_dynamic','언더스티어·지연 보완'),('dynamic_deadband1','직진 데드밴드 1')]:
        ax.plot(trace['time'],np.degrees(trace['outputs'][name]),label=label,alpha=.8)
    ax.set(title='가상 터널 커브 80 km/h · 회전율 비교',xlabel='시간 (s)',ylabel='차체 회전율 (°/s)');ax.legend(fontsize=9);ax.grid(alpha=.2)
    ax=axes[0,1];speeds=(20,40,80,90,110);biases=(-1,-.5,-.25,0,.25,.5,1)
    values=np.array([[next(c['yaw_only_path_error_m'] for c in result['zero_bias_sensitivity'] if c['kmh']==v and c['residual_zero_words']==b) for b in biases] for v in speeds])
    im=ax.imshow(values,origin='lower',aspect='auto',cmap='YlOrRd',vmin=0,vmax=60)
    ax.set_xticks(range(len(biases)),biases);ax.set_yticks(range(len(speeds)),speeds)
    for i in range(len(speeds)):
        for j in range(len(biases)):ax.text(j,i,f'{values[i,j]:.1f}',ha='center',va='center',color='white' if values[i,j]>40 else 'black')
    ax.set(title='직진인데 영점이 어긋난 경우 · 30초 경로 오차 (m)',xlabel='잔여 영점 오차 (조향값 단위)',ylabel='속도 (km/h)');fig.colorbar(im,ax=ax,shrink=.8)
    ax=axes[1,0];chosen=[r for r in result['nominal'] if r['scenario']['key'] in ('left20','slalom50','tunnel80','tunnel110','reverse5','wet')]
    x=np.arange(len(chosen));width=.35
    for off,name,label in [(-width/2,'calibrated_kinematic','기하학'),(width/2,'calibrated_dynamic','보완 모델')]:
        ax.bar(x+off,[r['models'][name]['heading_max_deg'] for r in chosen],width,label=label)
    ax.axhline(BUDGETS['heading_max_deg'],linestyle='--',color='red',label='실험 예산 3°')
    ax.set_xticks(x,['좌회전20','좌우50','터널80','터널110','후진5','노면변화60']);ax.set(title='이상적 교정 가정에서도 남는 방향 오차',ylabel='최대 누적 방향 오차 (°)');ax.legend(fontsize=9);ax.grid(axis='y',alpha=.2)
    ax=axes[1,1];trial=result['stress']['results']
    for kmh,color in [(40,'royalblue'),(90,'crimson')]:
        selected=[r for r in trial if r['kmh']==kmh]
        ax.scatter([r['metrics']['heading_max_deg'] for r in selected],[r['metrics']['path_max_m'] for r in selected],color=color,alpha=.8,label=f'{kmh} km/h')
    ax.axvline(3,color='red',linestyle='--');ax.axhline(5,color='red',linestyle='--')
    ax.set(title=f'교정·조향비·타이어 불확실성 {len(trial)}회 · 30초',xlabel='누적 방향 오차 (°)',ylabel='모델 경로 오차 (m)');ax.grid(alpha=.2);ax.legend(fontsize=9)
    fig.suptitle('속도＋조향값 → 회전율 추정 실험\n합성 시뮬레이션이며 실차·아이폰 내비 성능 검증이 아님',fontsize=17)
    fig.savefig(path,dpi=140);plt.close(fig)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--trials',type=int,default=48);p.add_argument('--local-rx',type=Path);a=p.parse_args()
    if not 2<=a.trials<=500:raise ValueError('Use 2..500 bounded stress trials')
    create_report(a.output,trials=a.trials,local_rx=a.local_rx)
