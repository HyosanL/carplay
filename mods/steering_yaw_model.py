"""Experimental numerical yaw model. NOT installed into CarPlay or the app.

No I/O, advertisements, gyro encoding or transport calls. A prediction is a
planar MODEL result, not a measurement of three gyro axes or absolute heading.
All physical calibration/evidence must be supplied, never learned from a
simulation pass or from the unlabelled normalized CAN word.
"""
from dataclasses import dataclass
import math


def finite(value):
    return not isinstance(value,bool) and isinstance(value,(float,int)) and math.isfinite(value)


@dataclass(frozen=True)
class Parameters:
    word_zero: float
    wheel_degrees_per_word: float
    word_left_sign: int
    steering_ratio: float
    wheelbase_m: float
    understeer_s2_per_m: float = 0.0
    lag_s: float = 0.0
    deadband_words: float = 0.0

    def __post_init__(self):
        if not all(finite(v) for v in (self.word_zero,self.wheel_degrees_per_word,
                self.steering_ratio,self.wheelbase_m,self.understeer_s2_per_m,self.lag_s,self.deadband_words)):
            raise ValueError('Nonfinite model parameter')
        if not (1<=self.word_zero<=1079 and 0<self.wheel_degrees_per_word<=10 and
                type(self.word_left_sign) is int and self.word_left_sign in (-1,1) and
                5<=self.steering_ratio<=30 and 1.5<=self.wheelbase_m<=4 and
                0<=self.understeer_s2_per_m<=.03 and 0<=self.lag_s<=1 and 0<=self.deadband_words<=5):
            raise ValueError('Outside experimental model bounds')


def target_yaw(parameters,word,kmh,gear):
    """Hypothetical planar rate, rad/s, left positive. No validity assertion."""
    if type(word) is not int or not 0<word<1080 or not finite(kmh) or not 0<=kmh<=255:
        raise ValueError('Invalid source values')
    if gear not in ('P','R','D'):raise ValueError('Unconfirmed gear')
    if gear=='P' and kmh>.5:raise ValueError('Moving park sample')
    if gear=='P' or kmh==0:return 0.0
    displacement=word-parameters.word_zero
    if abs(displacement)<=parameters.deadband_words:displacement=0.0
    wheel_deg=displacement*parameters.wheel_degrees_per_word*parameters.word_left_sign
    road_rad=math.radians(wheel_deg/parameters.steering_ratio)
    if abs(road_rad)>.7:raise ValueError('Outside planar front-wheel angle bound')
    velocity=kmh/3.6
    return (1 if gear=='D' else -1)*velocity*math.tan(road_rad)/(
        parameters.wheelbase_m+parameters.understeer_s2_per_m*velocity*velocity)


class Filter:
    """Optional first-order model response, not a gyro de-noiser."""
    def __init__(self,parameters):self.p=parameters;self.reset()
    def reset(self):self.previous_ms=None;self.rate=0.0;self.gear=None
    def step(self,ms,word,kmh,gear):
        if type(ms) is not int or ms<0:raise ValueError('Invalid monotonic time')
        if self.previous_ms is not None and ms<=self.previous_ms:raise ValueError('Time did not advance')
        target=target_yaw(self.p,word,kmh,gear)
        dt=(ms-self.previous_ms)/1000 if self.previous_ms is not None else 0.0
        if gear!=self.gear or dt>.5:self.rate=0.0
        if gear=='P' or kmh==0:self.rate=0.0
        elif self.p.lag_s==0:self.rate=target
        elif dt>0:self.rate+=(1-math.exp(-dt/self.p.lag_s))*(target-self.rate)
        self.previous_ms=ms;self.gear=gear
        return self.rate


@dataclass(frozen=True)
class Observation:
    ms: int
    speed_ms: int
    angle_ms: int
    word: int
    kmh: float
    gear: str
    generation: int
    validated_channel5_frames: bool


def input_reasons(observation,generation):
    o=observation;reasons=[]
    if not isinstance(o,Observation):return ['missing_observation']
    if not all(type(v) is int and v>=0 for v in (o.ms,o.speed_ms,o.angle_ms,o.generation)):
        return ['invalid_monotonic_metadata']
    if o.generation!=generation:reasons.append('old_session')
    if o.validated_channel5_frames is not True:reasons.append('unvalidated_frames')
    if type(o.word) is not int or not 0<o.word<1080:reasons.append('invalid_angle_word')
    if not finite(o.kmh) or not 0<=o.kmh<=255:reasons.append('invalid_speed')
    if o.gear not in ('P','R','D'):reasons.append('unknown_gear')
    elif o.gear=='P' and finite(o.kmh) and o.kmh>.5:reasons.append('moving_park')
    if not 0<=o.ms-o.speed_ms<=500:reasons.append('stale_or_future_speed')
    if not 0<=o.ms-o.angle_ms<=500:reasons.append('stale_or_future_angle')
    if abs(o.speed_ms-o.angle_ms)>200:reasons.append('unsynchronized_sources')
    return reasons


@dataclass(frozen=True)
class Evidence:
    origin: str = 'unverified'
    angle_calibrated: bool = False
    geometry_calibrated: bool = False
    dynamics_validated: bool = False
    axes_verified: bool = False
    gyro_encoder_verified: bool = False
    gyro_requested_same_session: bool = False
    owner_transport_verified: bool = False

    def missing(self):
        result=[] if self.origin=='vehicle' else ['not_vehicle_evidence']
        for name in ('angle_calibrated','geometry_calibrated','dynamics_validated','axes_verified',
                     'gyro_encoder_verified','gyro_requested_same_session','owner_transport_verified'):
            if getattr(self,name) is not True:result.append(name)
        return result


class GuardedYaw:
    """Release boundary. Never manufactures X/Y gyro values or a packet."""
    def __init__(self,parameters,evidence=Evidence(),generation=0):
        self.model=Filter(parameters);self.evidence=evidence;self.generation=generation
    def evaluate(self,observation):
        reasons=input_reasons(observation,self.generation)+self.evidence.missing()
        if reasons:
            self.model.reset()
            return dict(yaw_rad_s=None,modelled=True,reasons=reasons,packet=None,sent=False)
        if observation.kmh>120:
            self.model.reset()
            return dict(yaw_rad_s=None,modelled=True,reasons=['outside_speed_envelope'],packet=None,sent=False)
        try:
            target=target_yaw(self.model.p,observation.word,observation.kmh,observation.gear)
            # A response filter starting at zero must not hide an impossible
            # current steering/speed combination from the quality boundary.
            if abs(target)>math.radians(40) or abs(target)*observation.kmh/3.6>3:
                self.model.reset()
                return dict(yaw_rad_s=None,modelled=True,reasons=['outside_lateral_envelope'],packet=None,sent=False)
            rate=self.model.step(observation.ms,observation.word,observation.kmh,observation.gear)
        except ValueError:
            self.model.reset()
            return dict(yaw_rad_s=None,modelled=True,reasons=['invalid_model_step'],packet=None,sent=False)
        if abs(rate)>math.radians(40) or abs(rate)*observation.kmh/3.6>3:
            self.model.reset()
            return dict(yaw_rad_s=None,modelled=True,reasons=['outside_lateral_envelope'],packet=None,sent=False)
        return dict(yaw_rad_s=rate,modelled=True,reasons=[],packet=None,sent=False)
